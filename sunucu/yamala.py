"""SadTalker'ı güncel Python / numpy / torchvision ile çalışır hale getiren küçük yamalar.

Kullanım: python yamala.py /content/SadTalker
"""
import importlib.util
import pathlib
import sys


def degistir(yol: pathlib.Path, eski: str, yeni: str) -> None:
    metin = yol.read_text(encoding="utf-8")
    if yeni in metin:
        return
    if eski not in metin:
        print(f"UYARI: {yol} içinde beklenen metin yok, atlandı")
        return
    yol.write_text(metin.replace(eski, yeni), encoding="utf-8")
    print(f"yamalandı: {yol}")


def main() -> None:
    sadtalker = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "SadTalker")

    # numpy >= 1.24: farklı boyutlu dizilerden np.array kurulamıyor
    degistir(
        sadtalker / "src/face3d/util/preprocess.py",
        "trans_params = np.array([w0, h0, s, t[0], t[1]])",
        "trans_params = np.array([w0, h0, s, float(t[0]), float(t[1])])",
    )
    # numpy >= 1.24: np.float kaldırıldı
    degistir(
        sadtalker / "src/face3d/util/my_awing_arch.py",
        "preds.astype(np.float, copy=False)",
        "preds.astype(float, copy=False)",
    )

    # numpy >= 2.0: VisibleDeprecationWarning ana isim alanından kaldırıldı
    degistir(
        sadtalker / "src/face3d/util/preprocess.py",
        "category=np.VisibleDeprecationWarning",
        'category=getattr(np, "VisibleDeprecationWarning", None) or np.exceptions.VisibleDeprecationWarning',
    )
    # torch >= 2.6: torch.load varsayılan olarak weights_only=True, eski modeller yüklenemiyor
    degistir(
        sadtalker / "inference.py",
        "from glob import glob",
        "from glob import glob\n"
        "import torch as _torch\n"
        "_eski_yukle = _torch.load\n"
        "_torch.load = lambda *a, **k: _eski_yukle(*a, **{'weights_only': False, **k})",
    )

    # torchvision >= 0.17: functional_tensor modülü kaldırıldı (basicsr bunu kullanıyor)
    spec = importlib.util.find_spec("basicsr")
    if spec and spec.origin:
        deg = pathlib.Path(spec.origin).parent / "data/degradations.py"
        degistir(
            deg,
            "from torchvision.transforms.functional_tensor import rgb_to_grayscale",
            "from torchvision.transforms.functional import rgb_to_grayscale",
        )


if __name__ == "__main__":
    main()
