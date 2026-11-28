"""Make a GGUF's tensor types match a reference table (PAIRS.md: the tensor-matched stock arm).

  PYTHONPATH=<llama.cpp>/gguf-py python -m firstaid.tools.match_tensor_types SRC.gguf REF_TYPES.json OUT.gguf

Copies every tensor byte for byte, except F32 tensors that the reference stores as Q8_0: those are quantized to Q8_0
with gguf-py's reference implementation. Why: llama.cpp master (e412c6f, 2026-11-21) keeps Inkling's `.loop_`
control tensors in F32, but the uncensored GGUF under test was made with a build that quantized them to Q8_0, so
without this step the stock arm would differ in 144 small tensors. Metadata is copied unchanged.
"""
import json
import sys

import numpy as np
import gguf
from gguf.quants import quantize


def main(src, ref_path, out):
    ref = json.load(open(ref_path))
    r = gguf.GGUFReader(src)
    arch = r.fields["general.architecture"]
    arch = bytes(arch.parts[arch.data[0]]).decode()
    w = gguf.GGUFWriter(out, arch, endianess=r.endianess)
    for field in r.fields.values():
        if field.name == gguf.Keys.General.ARCHITECTURE or field.name.startswith("GGUF."):
            continue
        vt = field.types[0]
        sub = field.types[-1] if vt == gguf.GGUFValueType.ARRAY else None
        w.add_key_value(field.name, field.contents(), vt, sub_type=sub)
    plan, changed = [], 0
    for t in r.tensors:
        want = ref.get(t.name)
        if t.tensor_type.name == "F32" and want == "Q8_0":
            q = quantize(np.asarray(t.data, dtype=np.float32), gguf.GGMLQuantizationType.Q8_0)
            plan.append((t.name, q))
            w.add_tensor_info(t.name, q.shape, q.dtype, q.nbytes, raw_dtype=gguf.GGMLQuantizationType.Q8_0)
            changed += 1
        else:
            if want is not None and want != t.tensor_type.name:
                raise SystemExit(f"{t.name}: {t.tensor_type.name} vs reference {want}, not handled by this tool")
            plan.append((t.name, t.data))
            w.add_tensor_info(t.name, t.data.shape, t.data.dtype, t.data.nbytes, t.tensor_type)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_ti_data_to_file()
    for _, data in plan:
        w.write_tensor_data(data, tensor_endianess=r.endianess)
    w.close()
    got = {t.name: t.tensor_type.name for t in gguf.GGUFReader(out).tensors}
    bad = {k: (got.get(k), v) for k, v in ref.items() if got.get(k) != v}
    print(f"requantized {changed} tensors to Q8_0; mismatches vs reference: {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
