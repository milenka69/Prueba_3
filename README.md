# Links
Repositorio Github: https://github.com/milenka69/Prueba_3.git

Servidor Despliegue: https://milenka.pythonanywhere.com/

## Integrantes
Milenka Castillo
Sebastián Santander

## Como ejecutar localmente
Para ejecutar localmente debe: 
crear y activar el entorno virtual con: python -m venv .venv -> .\.venv\Scripts\activate
Instalar las dependencias en el archivo req.txt con: pip install -r req.txt
Aplicar migraciones de ser necesario: python.exe .\manage.py migrate 
Correr el servidor con: python.exe .\manage.py runserver

## Usuarios de prueba

Usuario - Correo - Contraseña - Grupo - Staff? - Superusuario?

admin admin@gmail.com - Inacap.2026 - Sin grupo - Si - Si
cocina cocina@gmail.com - Inacap.2026 - Cocina - Si - No
Cliente1 - cliente1@pasteleria.cl - Inacap.2026 - Sin grupo - No - No 
Cliente2 - cliente2@pasteleria.cl - Inacap.2026 - Sin grupo - No - No 

## Rutas de API

Ruta - Metodo - Exige token? - ejemplo

/api/lineas/ - GET - No - curl https://milenka.pythonanywhere.com/api/lineas/
/api/productos/ - GET - No - curl https://milenka.pythonanywhere.com/api/productos/?linea=1&buscar=pastel
/api/productos/<id>/ - GET - No - curl https://milenka.pythonanywhere.com/api/productos/1/
/api/productos/<id>/ - PATCH - Si - curl -X PATCH https://milenka.pythonanywhere.com/api/productos/1/ -H "Authorization: Bearer <TOKEN_STAFF>" -H "Content-Type: application/json" -d '{"precio": 20000, "stock": 10, "disponibleparaventa": true}'
/api/token/ - POST - No - curl -X POST https://milenka.pythonanywhere.com/api/token/ -H "Content-Type: application/json" -d '{"username": "Cliente1", "password": "<CLAVE>"}'
/api/token/refresh/ - POST - No - curl -X POST https://milenka.pythonanywhere.com/api/token/refresh/ -H "Content-Type: application/json" -d '{"refresh": "<TOKEN_REFRESH>"}'
/api/encargos/ - GET - Si - curl https://milenka.pythonanywhere.com/api/encargos/ -H "Authorization: Bearer <TOKEN_ACCESS>"
/api/encargos/ - POST - Si - curl -X POST https://milenka.pythonanywhere.com/api/encargos/ -H "Authorization: Bearer <TOKEN_ACCESS>" -H "Content-Type: application/json" -d '{"producto": 1, "unidadesApedir": 2, "fecharetiro": "2026-12-20"}'
/api/encargos/<id>/ - GET - Si - curl https://milenka.pythonanywhere.com/api/encargos/1/ -H "Authorization: Bearer <TOKEN_ACCESS>"