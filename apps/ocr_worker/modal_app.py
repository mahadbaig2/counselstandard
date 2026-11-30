"""Scale-to-zero Modal deployment for the token-protected OCR API.

Deploy with ``.venv/Scripts/modal.exe deploy apps/ocr_worker/modal_app.py``.
The ``counsel-standard-ocr`` Secret is populated from the ignored project .env by
``npm run env:sync -- --apply`` before deployment.
"""

import modal


image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install_from_requirements("apps/ocr_worker/requirements.txt")
    .add_local_python_source("apps.ocr_worker")
)

app = modal.App("counsel-standard-ocr")


@app.function(
    image=image,
    gpu="L4",
    secrets=[modal.Secret.from_name("counsel-standard-ocr")],
    max_containers=1,
    min_containers=0,
    timeout=600,
    startup_timeout=1200,
)
@modal.asgi_app()
def ocr_api():
    from apps.ocr_worker.server import app as web_app

    return web_app
