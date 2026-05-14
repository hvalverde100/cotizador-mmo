COTIZADOR MMO V9 - RENDER READY

Esta versión está preparada para Render.com.

ARCHIVOS CLAVE:
- app.py
- requirements.txt
- Procfile
- render.yaml
- templates/
- static/

CONFIGURACIÓN EN RENDER:
Build Command:
pip install -r requirements.txt

Start Command:
gunicorn app:app

Health Check:
https://TU-URL-DE-RENDER.onrender.com/health

USUARIO INICIAL:
usuario: admin
clave: admin123

IMPORTANTE:
Render gratis puede dormir la app si no se usa por un tiempo.
Para producción institucional se recomienda plan de pago básico.

DOMINIO:
Luego conectar:
cotizador.mercadomayoreo.com
como Custom Domain en Render y crear CNAME en cPanel.


V10 LIMPIEZA DE PRODUCTOS:
- Botón para desactivar productos duplicados.
- Botón para eliminar productos duplicados.
- Botón para desactivar todos los productos.
- Botón para eliminar todos los productos.
- Importación CSV ahora ignora duplicados por nombre + unidad.
