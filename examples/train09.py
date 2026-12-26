"""Controlled C (data) and D (width) fits. Same update count as v0.8."""
from pathlib import Path
import json,time,sys,hashlib,math,random
import torch
from torch.nn import functional as F
import numpy as np
import train08 as base
from train08 import CHUNK,BS,metrics
from gaps09 import SPEC

ROOT=Path('output/train09')
ARM=sys.argv[1]
assert ARM in ('C','D')
OUT=ROOT/ARM
OUT.mkdir(parents=True,exist_ok=True)
MODEL=OUT/'model.onnx'
base.W=64 if ARM=='D' else 32
GuitarNet=base.GuitarNet

def load(names):
    xs,ys,refs,lengths = [],[],[],[]
    for name in names:
        with np.load((ROOT if name in SPEC['training'] else base.OUT)/(name+'.npz')) as z:
            x,y = z['x'],z['y']
            pad = (-len(x))%CHUNK
            xs.append(np.pad(x,((0,pad),(0,0),(0,0))))
            ys.append(np.pad(y,((0,pad),(0,0),(0,0))))
            lengths.append(len(x))
            refs.append(z['notes'])
    x,y = [torch.from_numpy(np.concatenate(z)).view(-1,CHUNK,51,z[0].shape[-1]) for z in (xs,ys)]
    return x,y,refs,lengths


def fit():
    torch.manual_seed(SPEC['seed'])
    np.random.seed(SPEC['seed'])
    random.seed(SPEC['seed'])
    torch.set_num_threads(4)
    sets = json.loads(Path('evaluation/v08-split.json').read_bytes())
    print(torch.__version__,torch.cuda.get_device_name(0),flush=True)
    x,y,notes,_ = load(sets['train'])
    sample_count=len(x)
    steps=math.ceil(sample_count/BS)
    if ARM=='C':
        extra=json.loads((ROOT/'additional.json').read_bytes())
        assert set(extra).issubset(SPEC['training']) and extra
        xx,yy,nn,_=load(extra)
        x,y=torch.cat((x,xx)),torch.cat((y,yy))
        notes+=nn
        del xx,yy
    val = load(sets['validation'])
    val=(*[v.cuda() for v in val[:2]],*val[2:])
    print('steps per epoch',steps,'width',base.W,flush=True)
    net = GuitarNet().cuda().to(memory_format=torch.channels_last)
    count = sum(p.numel() for p in net.parameters())
    print(x.shape,sum(map(len,notes)),count,flush=True)
    opt = torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.004,fused=True)
    epochs = SPEC['epochs']
    scheduler = torch.optim.lr_scheduler.OneCycleLR(opt,.003,epochs=epochs,steps_per_epoch=steps,pct_start=.12)
    weights = torch.tensor([22.,4.],device='cuda')
    scaler = torch.amp.GradScaler('cuda')
    best = -1
    log = []
    checkpoint=OUT/'resume.pt'
    if checkpoint.exists():
        state=torch.load(checkpoint,map_location='cpu',weights_only=False)
        net.load_state_dict(state['net'])
        opt.load_state_dict(state['opt'])
        scheduler.load_state_dict(state['scheduler'])
        scaler.load_state_dict(state['scaler'])
        best,best_epoch,log=state['best'],state['best_epoch'],state['log']
        torch.set_rng_state(state['cpu'])
        torch.cuda.set_rng_state(state['gpu'])
        del state
    for epoch in range(len(log)+1,epochs+1):
        start = time.perf_counter()
        net.train()
        losses = []
        for ids in torch.randperm(len(x),device='cuda')[:sample_count].cpu().split(BS):
            batch,target = x[ids].cuda().float(),y[ids].cuda().float()
            # Simulate gain and smooth microphone response differences.
            eq = torch.randn(len(ids),1,1,1,device='cuda')*.18
            slope = torch.randn_like(eq)*.12
            batch[...,:13] += eq+slope*batch[...,26:27]
            opt.zero_grad(set_to_none=True)
            with torch.autocast('cuda',dtype=torch.float16):
                result = net(batch.permute(0,3,1,2)).permute(0,2,3,1)
                cost = F.binary_cross_entropy_with_logits(result[...,:2],target[...,:2],pos_weight=weights,reduction='none')
                loss = cost[...,0].mean()+cost[...,1].mean()*.4
                string_labels=target[...,2].reshape(-1).long()-1
                st = F.cross_entropy(result[...,2:].reshape(-1,6),string_labels,ignore_index=-1,reduction='sum')/(string_labels>=0).sum().clamp_min(1)
                loss = loss+.035*st
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            scheduler.step()
            losses.append(loss.detach())
        net.eval()
        f,acc = metrics(net,val)
        record = dict(epoch=epoch,proxy_f1=round(f,5),active_string_top1=round(acc,5),
                      loss=round(torch.stack(losses).mean().item(),6),seconds=round(time.perf_counter()-start,2))
        assert np.isfinite(record['loss'])
        log.append(record)
        print(record,flush=True)
        if f>best:
            best,best_epoch = f,epoch
            torch.save(net.state_dict(),OUT/'best.pt')
        torch.save(dict(net=net.state_dict(),opt=opt.state_dict(),scheduler=scheduler.state_dict(),
            scaler=scaler.state_dict(),best=best,best_epoch=best_epoch,log=log,
            cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),OUT/'next.pt')
        (OUT/'next.pt').replace(checkpoint)
        (OUT/'log.json').write_text(json.dumps(dict(seed=SPEC['seed'],channels=base.W,steps=steps,parameters=count,train_notes=sum(map(len,notes)),
            torch=torch.__version__,device=torch.cuda.get_device_name(0),best_epoch=best_epoch,epochs=log),indent=2))
    export()


def export():
    import onnxruntime as ort
    net = GuitarNet().eval()
    net.load_state_dict(torch.load(OUT/'best.pt',map_location='cpu',weights_only=True))
    dest = MODEL
    torch.onnx.export(net,torch.zeros(1,27,192,51),str(dest),opset_version=17,dynamo=False,
                      input_names=['spec'],output_names=['pred'],
                      dynamic_axes={'spec':{2:'frames'},'pred':{2:'frames'}})
    run = ort.InferenceSession(str(dest),providers=['CPUExecutionProvider'])
    x = torch.randn(1,27,251,51)
    diff = np.max(np.abs(net(x).detach().numpy()-run.run(None,{'spec':x.numpy()})[0]))
    print('ONNX max error',diff,dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())
    assert diff<.0002


if __name__=='__main__':
    export() if '--export' in sys.argv else fit()
