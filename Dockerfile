# Imagen para desplegar el visor. Sin Node: el frontend son modulos ES y CSS
# escritos a mano, no hay paso de compilacion que ejecutar.
FROM python:3.12-slim

# geopandas, pyogrio y rasterio traen sus binarios en la rueda, asi que no
# hace falta compilar GDAL. curl queda para la comprobacion de salud.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Primero las dependencias: si no cambian, esta capa se reaprovecha.
COPY webapp/requirements.txt webapp/requirements.txt
RUN pip install --no-cache-dir -r webapp/requirements.txt

# Los datos de campo y los logos viven en la raiz del repositorio: data.py
# los busca ahi (RAIZ = dos niveles por encima de backend/). El modulo del
# PDF tambien, y reporte.py lo importa de ahi en vez de duplicarlo.
# El .pkl del modelo NO entra: pesa 77 MB y el visor no lo usa — lo que
# mapea son datos de campo interpolados, no predicciones.
COPY pdf_report_module.py INDICES_completo.csv modelo_rf_v3_meta.json ./
COPY logo_uanl.png logo_fic.png logo_geomatica.png ./
COPY webapp ./webapp

# Los rasteres propios NO van en la imagen: pesan mas que todo lo demas
# junto. Se montan en RASTERS_DIR, o se deja la variable sin poner y la
# seccion "Imagenes propias" simplemente no aparece.
ENV RASTERS_DIR=/datos/rasters \
    PYTHONUNBUFFERED=1 \
    PORT=8000

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD curl -fsS "http://localhost:${PORT}/api/salud" || exit 1

# Un solo worker: Earth Engine se inicializa una vez por proceso y cada
# worker repetiria ese arranque y su cuota.
# --app-dir es la misma forma con la que se arranca en local, y la que
# reporte.py espera: el modulo del PDF lo busca en la raiz y se la anade al
# sys.path el solo.
CMD ["sh", "-c", "uvicorn --app-dir /app/webapp backend.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
