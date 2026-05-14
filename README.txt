COTIZADOR INSTITUCIONAL MERCADO MAYOREO ONLINE - V4

MEJORAS INCLUIDAS:
- Edición de usuarios existentes.
- Activar/desactivar usuarios.
- Edición de centros existentes.
- Activar/desactivar centros sin perder historial.

- Login admin y clientes.
- Panel administrativo con resumen.
- Cotizador cliente más moderno.
- Buscador de productos en tiempo real.
- Productos favoritos/frecuentes.
- Repetir última cotización.
- Estados de cotización.
- Detalle de cotización.
- PDF automático profesional.
- El cliente conserva historial de cotizaciones enviadas.
- El cliente puede descargar PDF después de enviar y desde Mis cotizaciones.
- Gestión de productos.
- Gestión de centros.
- Gestión de usuarios.
- Importar productos desde CSV.
- Exportar productos CSV.
- Base de datos SQLite.

USUARIOS DE PRUEBA:

ADMIN:
usuario: admin
clave: admin123

CLIENTE:
usuario: roblealto
clave: roble123

INSTALACIÓN:

1. Descomprimir la carpeta.
2. Abrir PowerShell dentro de la carpeta.
3. Ejecutar:

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py

4. Abrir en navegador:

http://127.0.0.1:5000

IMPORTAR PRODUCTOS:
Desde el panel admin entrar a Productos.
Puede importar CSV con columnas:
nombre,unidad,precio,categoria,codigo

Ejemplo:
Zanahoria,Kilo,875,Verduras,ZAN001
Papa,Kilo,950,Verduras,PAP001

BRANDING:
- Logo institucional integrado.
- Créditos personalizados Mercado Mayoreo Online.


V6 LOGO REAL:
- Logo oficial redondo integrado.
- Logo optimizado para header, login, PDF y favicon.


V7 PRODUCCIÓN LIMPIA:
- Eliminados productos demo.
- Eliminados centros demo.
- Eliminados mensajes demo del login.
- Solo queda usuario admin inicial:
    usuario: admin
    clave: admin123

IMPORTANTE:
Eliminar el archivo .db anterior para iniciar limpio.
