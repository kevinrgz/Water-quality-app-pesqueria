# Publicar el visor en Cloud Run

Todo esto se hace **desde el navegador**, en Cloud Shell. No hay que instalar
`gcloud` ni Docker en tu equipo.

El proyecto es el mismo que ya usa Earth Engine, `ee-krodriguezg96`, y esa es
la gracia: el servicio se autentica con la identidad que Google le cuelga, de
modo que **no hay ninguna clave privada que guardar ni que proteger**.

---

## 1. Abrir Cloud Shell

Entra en <https://console.cloud.google.com> y pulsa el icono de la consola
(`>_`) arriba a la derecha. Se abre una terminal dentro del navegador, con
todo instalado y gratis.

## 2. Traer el código

```
git clone https://github.com/kevinrgz/Water-quality-app-pesqueria.git
cd Water-quality-app-pesqueria
git checkout app-v2
```

## 3. Preparar el proyecto

```
gcloud config set project ee-krodriguezg96
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com earthengine.googleapis.com
```

## 4. Desplegar

```
gcloud run deploy wq \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --service-account streamlit-wq-app@ee-krodriguezg96.iam.gserviceaccount.com \
  --set-env-vars GEE_PROJECT=ee-krodriguezg96 \
  --memory 1Gi --cpu 1 \
  --max-instances 2 \
  --timeout 300
```

Tarda unos minutos la primera vez: construye la imagen en la nube. Al acabar
imprime la dirección pública. Ábrela y comprueba `/api/salud`: tiene que
decir `"gee": true`.

**Por qué cada opción:**

| Opción | Razón |
|---|---|
| `--service-account` | La cuenta que ya tiene permiso de Earth Engine. Sin clave: el servicio usa su identidad. |
| `--memory 1Gi` | El pico medido generando el PDF completo fue de 260 MB. 1 GiB deja holgura de sobra. |
| `--max-instances 2` | Tope de gasto. Aunque alguien martillee la página, no se multiplica solo. |
| `--timeout 300` | Un PDF completo tarda unos segundos; 5 minutos cubre el peor caso con margen. |
| `--allow-unauthenticated` | Es una página pública: cualquiera puede abrirla. |

## 5. Las imágenes de 2,5 m (opcional)

Sin esto la aplicación funciona igual: la sección «Imágenes propias»
simplemente no aparece.

Los `.tif` están solo en tu equipo, fuera del repositorio. Créales un cubo y
súbelos con el botón de subida de Cloud Shell (los tres puntos de la
terminal, «Subir»):

```
gcloud storage buckets create gs://wq-rasteres-ee-krodriguezg96 --location us-central1
gcloud storage cp *.tif gs://wq-rasteres-ee-krodriguezg96/
```

Y móntalos en el servicio:

```
gcloud run services update wq --region us-central1 \
  --add-volume name=rasteres,type=cloud-storage,bucket=wq-rasteres-ee-krodriguezg96 \
  --add-volume-mount volume=rasteres,mount-path=/datos/rasters
```

`RASTERS_DIR` ya apunta a `/datos/rasters` en el `Dockerfile`, así que no hay
nada más que tocar. Para añadir una imagen nueva basta con copiarla al cubo:
no hay que volver a desplegar.

## 6. Poner un tope de gasto

Facturación → Presupuestos y alertas → Crear presupuesto, importe 1 €, avisos
al 50 % y al 100 %. Con el uso de una página de tesis no deberías acercarte,
pero así te enteras si algo se desmadra.

## 7. Borrar la clave que se filtró

Este es el paso que cierra el asunto. Una vez el servicio funciona con su
identidad, **la clave privada ya no hace falta para nada**:

IAM → Cuentas de servicio → `streamlit-wq-app@ee-krodriguezg96` → Claves →
borrar `f0639cdf533d99b9e306e3299012109a16c94778`.

Ojo: esa clave es la que usa la aplicación de Streamlit. Si la quieres seguir
teniendo en pie, créale una nueva **antes** de borrar la vieja y actualiza el
secreto en Streamlit Cloud.

---

## Qué entra en el plan gratuito

Cloud Run regala al mes 2 millones de peticiones, 180 000 segundos de CPU y
360 000 GiB-segundo. Con 1 GiB de memoria eso son unas **100 horas de uso
activo al mes**, y el servicio baja a cero cuando nadie lo visita. Una página
de tesis no se acerca.

Lo único que puede costar unos céntimos es el almacén de la imagen del
contenedor, si pasa del medio giga gratuito del registro. Para evitarlo,
borra de vez en cuando las versiones viejas en Artifact Registry.
