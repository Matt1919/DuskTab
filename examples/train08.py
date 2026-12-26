"""Train a small temporal guitar net. No previous song or blind labels are loaded."""
from pathlib import Path
import json, time, random, sys, hashlib
import torch
from torch import nn
from torch.nn import functional as F
import numpy as np
from data08 import SPEC, OUT

W = 32
CHUNK = 192
BS = 24


class Block(nn.Module):
    def __init__(self, dilation, width):
        super().__init__()
        self.body = nn.Sequential(
            nn.Conv2d(W,W,(3,width),padding=(dilation,width//2),dilation=(dilation,1),bias=False),
            nn.BatchNorm2d(W),nn.SiLU(),
            nn.Conv2d(W,W,1,bias=False),nn.BatchNorm2d(W))
    def forward(self,x):
        return F.silu(self.body(x)+x)


class GuitarNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.trunk = nn.Sequential(nn.Conv2d(27,W,(3,3),padding=1,bias=False),nn.BatchNorm2d(W),nn.SiLU(),
            Block(1,3),Block(2,3),Block(4,1),Block(8,1),Block(1,3))
        self.notes = nn.Conv2d(W,2,1)
        self.strings = nn.Sequential(nn.Conv2d(W+1,24,1),nn.SiLU(),nn.Conv2d(24,6,1))
    def forward(self,x):
        h = self.trunk(x)
        return torch.cat((self.notes(h),self.strings(torch.cat((h,x[:,26:]),dim=1))),dim=1)


def load(names):
    xs,ys,refs,lengths = [],[],[],[]
    for name in names:
        with np.load(OUT/(name+'.npz')) as z:
            x,y = z['x'],z['y']
            pad = (-len(x))%CHUNK
            xs.append(np.pad(x,((0,pad),(0,0),(0,0))))
            ys.append(np.pad(y,((0,pad),(0,0),(0,0))))
            lengths.append(len(x))
            refs.append(z['notes'])
    x,y = [torch.from_numpy(np.concatenate(z)).view(-1,CHUNK,51,z[0].shape[-1]).cuda() for z in (xs,ys)]
    return x,y,refs,lengths


def metrics(net,valid):
    x,y,refs,lengths = valid
    with torch.no_grad(),torch.autocast('cuda',dtype=torch.float16):
        out = torch.cat([net(b.permute(0,3,1,2)) for b in x.split(BS)],dim=0)
        s = out[:,2:].argmax(1)+1
        active = y[...,1]>.5
        acc = (s[active]==y[...,2][active]).float().mean().item()
        onset = out[:,0].reshape(-1,51).float().sigmoid()
        peaks = (F.max_pool1d(onset.T[None],7,1,3)[0].T==onset)&(onset>.15)
        gold = y[...,0].reshape(-1,51)>.9
        hit = F.max_pool1d(gold.T[None].float(),5,1,2)[0].T[peaks]
        # Proxy for checkpointing only. Decode each complete clip for final selection.
        sel = onset[peaks][:,None]>=torch.arange(.2,.96,.05,device='cuda')
        f = 2*(hit[:,None]*sel).sum(0)/(sel.sum(0)+gold.sum())
        return float(f.max()),acc


def fit():
    torch.manual_seed(SPEC['seed'])
    np.random.seed(SPEC['seed'])
    random.seed(SPEC['seed'])
    torch.set_num_threads(4)
    sets = json.loads(Path('evaluation/v08-split.json').read_bytes())
    print(torch.__version__,torch.cuda.get_device_name(0),flush=True)
    x,y,notes,_ = load(sets['train'])
    val = load(sets['validation'])
    net = GuitarNet().cuda().to(memory_format=torch.channels_last)
    count = sum(p.numel() for p in net.parameters())
    print(x.shape,sum(map(len,notes)),count,flush=True)
    opt = torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.004,fused=True)
    epochs = SPEC['epochs']
    scheduler = torch.optim.lr_scheduler.OneCycleLR(opt,.003,epochs=epochs,steps_per_epoch=(len(x)+BS-1)//BS,pct_start=.12)
    weights = torch.tensor([22.,4.],device='cuda')
    scaler = torch.amp.GradScaler('cuda')
    best = -1
    log = []
    for epoch in range(1,epochs+1):
        start = time.perf_counter()
        net.train()
        losses = []
        for ids in torch.randperm(len(x),device='cuda').split(BS):
            batch,target = x[ids].float(),y[ids].float()
            # Simulate gain and smooth microphone response differences.
            eq = torch.randn(len(ids),1,1,1,device='cuda')*.18
            slope = torch.randn_like(eq)*.12
            batch[...,:13] += eq+slope*batch[...,26:27]
            opt.zero_grad(set_to_none=True)
            with torch.autocast('cuda',dtype=torch.float16):
                result = net(batch.permute(0,3,1,2)).permute(0,2,3,1)
                cost = F.binary_cross_entropy_with_logits(result[...,:2],target[...,:2],pos_weight=weights,reduction='none')
                loss = cost[...,0].mean()+cost[...,1].mean()*.4
                st = F.cross_entropy(result[...,2:].reshape(-1,6),target[...,2].reshape(-1).long()-1,ignore_index=-1)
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
        log.append(record)
        print(record,flush=True)
        if f>best:
            best,best_epoch = f,epoch
            torch.save(net.state_dict(),OUT/'best.pt')
        (OUT/'log.json').write_text(json.dumps(dict(seed=SPEC['seed'],parameters=count,train_notes=sum(map(len,notes)),
            torch=torch.__version__,device=torch.cuda.get_device_name(0),best_epoch=best_epoch,epochs=log),indent=2))
    export()


def export():
    import onnxruntime as ort
    net = GuitarNet().eval()
    net.load_state_dict(torch.load(OUT/'best.pt',map_location='cpu',weights_only=True))
    dest = Path('src/guitar_poc/guitar08.onnx')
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
