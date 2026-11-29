import cv2
import numpy as np
import requests
import streamlit as st
from ocr_pipeline import analizar_imagen, cargar_modelo_ocr

st.set_page_config(page_title="OCR Envases Farmacéuticos", layout="wide")
st.title("Dashboard OCR — Lectura de Envases")


@st.cache_resource
def get_ocr():
    return cargar_modelo_ocr()


ocr = get_ocr()

with st.sidebar:
    st.header("Configuración")
    api_url = st.text_input("URL del servidor de cámara", value="http://localhost:8000")


def capturar_frame_mjpeg(stream_url: str) -> np.ndarray | None:
    """Extrae un fotograma JPEG del stream MJPEG (/api/camera-stream)."""
    try:
        with requests.get(stream_url, stream=True, timeout=5) as r:
            r.raise_for_status()
            buffer = b""
            for chunk in r.iter_content(chunk_size=4096):
                buffer += chunk
                inicio = buffer.find(b"\xff\xd8")
                fin = buffer.find(b"\xff\xd9")
                if inicio != -1 and fin != -1 and fin > inicio:
                    jpg = buffer[inicio : fin + 2]
                    arr = np.frombuffer(jpg, dtype=np.uint8)
                    return cv2.imdecode(arr, cv2.IMREAD_COLOR)
    except Exception as e:
        st.error(f"Error al capturar fotograma desde {stream_url}: {e}")
    return None


def renderizar_resultados(img_bgr: np.ndarray):
    with st.spinner("Ejecutando PaddleOCR..."):
        resultado = analizar_imagen(ocr, img_bgr)

    st.divider()
    col_img, col_res = st.columns([1, 1])

    with col_img:
        st.subheader("Imagen analizada")
        st.image(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB), use_container_width=True)

    with col_res:
        st.subheader("Resultados extraídos")
        campos = resultado["campos"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Lote", campos.get("lote") or "—")
        c2.metric("Caducidad", campos.get("caducidad") or "—")
        c3.metric("Código", campos.get("codigo") or "—")

        st.text_area(
            "Texto detectado por PaddleOCR",
            value=resultado["texto_ocr"] or "No se detectó texto.",
            height=220,
        )


# --- LAS DOS PARTES DEL DASHBOARD ---
tab_camara, tab_subida = st.tabs(["Cámara en directo", "Subir imagen"])

with tab_camara:
    modo_camara = st.radio(
        "Origen de cámara",
        ["Webcam local (pruebas en este PC)", "Servidor cámara FFmpeg (/api/camera-stream)"],
        horizontal=True,
    )

    if modo_camara == "Webcam local (pruebas en este PC)":
        foto_camara = st.camera_input("Haz una foto al envase")
        if foto_camara is not None:
            bytes_img = np.frombuffer(foto_camara.getvalue(), dtype=np.uint8)
            img_bgr = cv2.imdecode(bytes_img, cv2.IMREAD_COLOR)
            if img_bgr is not None:
                renderizar_resultados(img_bgr)
    else:
        col_btn, _ = st.columns([1, 3])
        with col_btn:
            if st.button("Comprobar conexión"):
                try:
                    resp = requests.get(f"{api_url.rstrip('/')}/api/check-camera", timeout=3).json()
                    if resp.get("online"):
                        st.success("Cámara en línea")
                    else:
                        st.warning("Cámara fuera de línea (reconectando...)")
                except Exception:
                    st.error("No se puede conectar con el servidor de cámara")

        st.markdown(
            f'<img src="{api_url.rstrip("/")}/api/camera-stream" width="640" style="border-radius: 8px; border: 1px solid #ddd;" />',
            unsafe_allow_html=True,
        )

        if st.button("Capturar fotograma y analizar", type="primary"):
            frame = capturar_frame_mjpeg(f"{api_url.rstrip('/')}/api/camera-stream")
            if frame is not None:
                renderizar_resultados(frame)

with tab_subida:
    archivo = st.file_uploader("Selecciona una imagen", type=["png", "jpg", "jpeg"])
    if archivo is not None:
        bytes_img = np.frombuffer(archivo.read(), dtype=np.uint8)
        img_bgr = cv2.imdecode(bytes_img, cv2.IMREAD_COLOR)
        if img_bgr is not None:
            renderizar_resultados(img_bgr)