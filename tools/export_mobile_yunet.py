"""Exporter les convolutions de YuNet 2023mar pour le Worker du téléphone.

Depuis la racine, avec onnx 1.24 et le modèle vérifié par preparer_visage.py :
python -B -m tools.export_mobile_yunet
"""
from itertools import chain
import onnx
from onnx.numpy_helper import to_array

from preparer_visage import verify


def export():
    source = verify()
    model = onnx.load(source)
    tensors = {tensor.name: tensor for tensor in model.graph.initializer}
    layers = [node for node in model.graph.node if node.op_type == "Conv"]
    assert len(layers) == 53
    # Ordre du graphe, noyaux OIHW et biais, sans changement de précision.
    payload = b"".join(to_array(tensors[name]).astype("<f4").tobytes()
                       for name in chain.from_iterable(node.input[1:] for node in layers))
    target = source.parents[2] / "apps/terminal/vendor/vision/yunet-2023mar.bin"
    target.write_bytes(payload)


if __name__ == "__main__":
    export()
