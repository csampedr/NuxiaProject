import os
import cv2
import numpy as np
from paddleocr import PaddleOCR
from master_function import funcion_maestra  # <-- Importada desde el nuevo archivo

os.environ["FLAGS_use_mkldnn"] = "0"


def cargar_modelo_ocr() -> PaddleOCR:
    return PaddleOCR(
        lang="es",
        use_angle_cls=True,
        enable_mkldnn=False,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
    )


def pipeline_reescalado_bilateral(img_bgr: np.ndarray) -> np.ndarray:
    """Filtro ganador del proyecto: Reescalado 2x + Filtro Bilateral."""
    h, w = img_bgr.shape[:2]
    if max(h, w) < 1500:
        img_bgr = cv2.resize(img_bgr, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)
    filtered = cv2.bilateralFilter(img_bgr, d=7, sigmaColor=50, sigmaSpace=50)
    return np.ascontiguousarray(filtered, dtype=np.uint8)


def extraer_texto_paddle(ocr: PaddleOCR, img: np.ndarray) -> list[str]:
    if hasattr(ocr, "predict"):
        prediccion = ocr.predict(img)
    else:
        prediccion = ocr.ocr(img, cls=True)

    rec_texts = []
    if not prediccion:
        return rec_texts

    for item in prediccion:
        if item is None:
            continue
        if hasattr(item, "rec_texts"):
            rec_texts.extend([str(t) for t in item.rec_texts])
        elif isinstance(item, dict) and "rec_texts" in item:
            rec_texts.extend([str(t) for t in item["rec_texts"]])
        elif isinstance(item, list):
            for line in item:
                if isinstance(line, (list, tuple)) and len(line) >= 2:
                    texto = line[1][0] if isinstance(line[1], (list, tuple)) else line[1]
                    rec_texts.append(str(texto))
    return rec_texts


def analizar_imagen(ocr: PaddleOCR, img_bgr: np.ndarray) -> dict:
    # 1. Primera pasada sobre la imagen original (Baseline del cuaderno)
    lineas = extraer_texto_paddle(ocr, img_bgr)
    texto_ocr = "\n".join(lineas)
    campos = funcion_maestra(texto_ocr)

    # 2. Respaldo automático: solo si falta lote o fecha_caducidad
    if campos.get("lote") is None or campos.get("fecha_caducidad") is None:
        img_filtrada = pipeline_reescalado_bilateral(img_bgr)
        lineas_filt = extraer_texto_paddle(ocr, img_filtrada)
        texto_filt = "\n".join(lineas_filt)
        campos_filt = funcion_maestra(texto_filt)

        for k in ("lote", "fecha_fabricacion", "fecha_caducidad"):
            if campos.get(k) is None and campos_filt.get(k) is not None:
                campos[k] = campos_filt[k]
                texto_ocr = texto_filt

    return {
        "texto_ocr": texto_ocr,
        "campos": campos,
    }