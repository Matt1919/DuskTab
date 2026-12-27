"""Rebuild the small SIMD kernel and tensor index. Run with onnx and wasmtime."""
import json
from hashlib import sha256
from pathlib import Path

import onnx
from wasmtime import wat2wasm

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'transcribe'


def kernel():
    # Accumulate a row of a convolution at all 51 pitch positions. Keep
    # 32 outputs in SIMD registers while walking contiguous input channels.
    def lanes(body):
        return '\n'.join(body(i, i * 16) for i in range(8))

    return f"""(module
      (memory (export "memory") 256)
      (func (export "row") (param $x i32) (param $w i32) (param $out i32)
          (param $n i32) (param $stride i32)
        (local $p i32) (local $u i32) (local $v i32) (local $end i32) (local $a v128)
        {lanes(lambda i, _: f'(local $b{i} v128)')}
        (local.set $p (i32.const 51))
        (loop $pitch
          (local.set $u (local.get $x))
          (local.set $v (local.get $w))
          (local.set $end (i32.add (local.get $u) (local.get $n)))
          {lanes(lambda i, off: f'(local.set $b{i} (v128.load offset={off} (local.get $out)))')}
          (loop $dot
            (local.set $a (v128.load32_splat (local.get $u)))
            {lanes(lambda i, off: f'(local.set $b{i} (f32x4.add (local.get $b{i}) (f32x4.mul (local.get $a) (v128.load offset={off} (local.get $v)))))')}
            (local.set $u (i32.add (local.get $u) (i32.const 4)))
            (local.set $v (i32.add (local.get $v) (i32.const 128)))
            (br_if $dot (i32.lt_u (local.get $u) (local.get $end))))
          {lanes(lambda i, off: f'(v128.store offset={off} (local.get $out) (local.get $b{i}))')}
          (local.set $out (i32.add (local.get $out) (i32.const 128)))
          (local.set $x (i32.add (local.get $x) (local.get $stride)))
          (local.set $p (i32.sub (local.get $p) (i32.const 1)))
          (br_if $pitch (local.get $p)))))"""


def main():
    model = (ROOT / 'src/guitar_poc/guitar08.onnx').read_bytes()
    graph = onnx.load_model_from_string(model).graph
    tensors = {t.name: t for t in graph.initializer}

    def offset(key):
        data = tensors[key].raw_data
        assert data and model.count(data) == 1
        return model.index(data)

    layers = []
    for node in graph.node:
        if node.op_type == 'Conv':
            _, weight, bias = node.input
            step = next(a.ints[0] for a in node.attribute if a.name == 'dilations')
            layers.append([offset(weight), offset(bias), *tensors[weight].dims, step])
    assert len(layers) == 14
    index = dict(sha256=sha256(model).hexdigest(), layers=layers)
    (DEST / 'layers.json').write_text(json.dumps(index, indent=2) + '\n', encoding='utf-8')
    (DEST / 'row.wasm').write_bytes(wat2wasm(kernel()))


if __name__ == '__main__':
    main()
