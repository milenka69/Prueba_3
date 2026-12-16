import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import Encargos, Linea, Producto

User = get_user_model()


class PublicCatalogAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.linea_tortas = Linea.objects.create(nombre='Tortas')
        cls.linea_postres = Linea.objects.create(nombre='Postres')
        cls.torta = Producto.objects.create(
            Linea=cls.linea_tortas,
            nombre='Torta de Chocolate',
            descripcion='Bizcocho húmedo de cacao',
            porciones=12,
            aptoceliacos=False,
            stock=5,
            precio=20000,
            disponibleparaventa=True,
        )
        cls.torta_agotada = Producto.objects.create(
            Linea=cls.linea_tortas,
            nombre='Torta Tres Leches',
            descripcion='Tradicional',
            porciones=10,
            aptoceliacos=False,
            stock=0,
            precio=18000,
            disponibleparaventa=True,
        )
        cls.postre = Producto.objects.create(
            Linea=cls.linea_postres,
            nombre='Bavaroise de Frambuesa',
            descripcion='Postre frío',
            porciones=6,
            aptoceliacos=True,
            stock=3,
            precio=12000,
            disponibleparaventa=True,
        )
        cls.no_disponible = Producto.objects.create(
            Linea=cls.linea_postres,
            nombre='Postre Oculto',
            descripcion='No disponible',
            porciones=4,
            aptoceliacos=False,
            stock=4,
            precio=9000,
            disponibleparaventa=False,
        )

    def test_listar_lineas_sin_token(self):
        response = self.client.get(reverse('api_lineas'))
        self.assertEqual(response.status_code, 200)
        nombres = [item['nombre'] for item in response.json()]
        self.assertEqual(nombres, ['Postres', 'Tortas'])

    def test_listar_productos_disponibles_con_campos_y_url_imagen_completa(self):
        with tempfile.TemporaryDirectory() as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):
                imagen = SimpleUploadedFile(
                    'torta.jpg',
                    b'\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;',
                    content_type='image/gif',
                )
                self.torta.imagen = imagen
                self.torta.save()

                response = self.client.get(reverse('api_productos'))
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(len(data), 3)

                por_id = {item['id']: item for item in data}
                self.assertNotIn(self.no_disponible.pk, por_id)

                torta_json = por_id[self.torta.pk]
                self.assertEqual(torta_json['linea'], 'Tortas')
                self.assertEqual(torta_json['precio'], 20000)
                self.assertEqual(torta_json['stock'], 5)
                self.assertFalse(torta_json['agotado'])
                self.assertTrue(torta_json['imagen'].startswith('http://testserver/media/'))

                agotada_json = por_id[self.torta_agotada.pk]
                self.assertTrue(agotada_json['agotado'])
                self.assertIsNone(agotada_json['imagen'])

    def test_filtrar_y_buscar_productos(self):
        url = reverse('api_productos')

        por_linea = self.client.get(url, {'linea': self.linea_tortas.pk})
        self.assertEqual(por_linea.status_code, 200)
        self.assertEqual(
            {item['id'] for item in por_linea.json()},
            {self.torta.pk, self.torta_agotada.pk},
        )

        por_nombre = self.client.get(url, {'buscar': 'torta'})
        self.assertEqual(por_nombre.status_code, 200)
        self.assertEqual(
            {item['id'] for item in por_nombre.json()},
            {self.torta.pk, self.torta_agotada.pk},
        )

        combinado = self.client.get(url, {'linea': self.linea_tortas.pk, 'buscar': 'chocolate'})
        self.assertEqual(combinado.status_code, 200)
        self.assertEqual([item['id'] for item in combinado.json()], [self.torta.pk])

        linea_invalida = self.client.get(url, {'linea': 'no-es-numero'})
        self.assertEqual(linea_invalida.status_code, 200)
        self.assertEqual(linea_invalida.json(), [])

    def test_detalle_producto_disponible_y_404_si_no_disponible_o_inexistente(self):
        ok = self.client.get(reverse('api_producto_detalle', args=[self.postre.pk]))
        self.assertEqual(ok.status_code, 200)
        data = ok.json()
        self.assertEqual(data['id'], self.postre.pk)
        self.assertEqual(data['linea'], 'Postres')
        self.assertEqual(data['precio'], 12000)
        self.assertEqual(data['stock'], 3)
        self.assertFalse(data['agotado'])

        no_disp = self.client.get(reverse('api_producto_detalle', args=[self.no_disponible.pk]))
        self.assertEqual(no_disp.status_code, 404)

        inexistente = self.client.get(reverse('api_producto_detalle', args=[999999]))
        self.assertEqual(inexistente.status_code, 404)

    def test_escritura_sin_token_es_rechazada(self):
        lineas_url = reverse('api_lineas')
        productos_url = reverse('api_productos')
        detalle_url = reverse('api_producto_detalle', args=[self.torta.pk])

        self.assertGreaterEqual(self.client.post(lineas_url, {'nombre': 'Galletas'}, format='json').status_code, 400)
        self.assertGreaterEqual(self.client.post(productos_url, {'nombre': 'Nuevo'}, format='json').status_code, 400)

        for metodo in ('put', 'patch', 'delete'):
            with self.subTest(metodo=metodo):
                respuesta_linea = getattr(self.client, metodo)(lineas_url, {'nombre': 'X'}, format='json')
                respuesta_prod = getattr(self.client, metodo)(detalle_url, {'precio': 1}, format='json')
                self.assertEqual(respuesta_linea.status_code, 405)
                if metodo == 'delete':
                    self.assertEqual(respuesta_prod.status_code, 405)
                else:
                    self.assertEqual(respuesta_prod.status_code, 401)

        self.assertEqual(Linea.objects.count(), 2)
        self.assertEqual(Producto.objects.count(), 4)
        self.torta.refresh_from_db()
        self.assertEqual(self.torta.precio, 20000)


class PrivateAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.linea = Linea.objects.create(nombre='Tortas')
        cls.producto = Producto.objects.create(
            Linea=cls.linea,
            nombre='Torta Lúcuma',
            descripcion='Bizcocho con manjar y lúcuma',
            porciones=10,
            aptoceliacos=False,
            stock=4,
            precio=22000,
            disponibleparaventa=True,
        )
        cls.agotado = Producto.objects.create(
            Linea=cls.linea,
            nombre='Torta Agotada',
            descripcion='Sin stock',
            porciones=8,
            aptoceliacos=False,
            stock=0,
            precio=15000,
            disponibleparaventa=True,
        )
        cls.no_disponible = Producto.objects.create(
            Linea=cls.linea,
            nombre='Torta Oculta',
            descripcion='No disponible',
            porciones=8,
            aptoceliacos=False,
            stock=5,
            precio=19000,
            disponibleparaventa=False,
        )
        cls.cliente_user = User.objects.create_user(
            username='cliente1',
            first_name='Carla Soto',
            email='carla@example.com',
            password='PasswordSegura1!',
        )
        cls.otro_user = User.objects.create_user(
            username='cliente2',
            first_name='Luis Díaz',
            email='luis@example.com',
            password='PasswordSegura2!',
        )
        cls.staff_user = User.objects.create_user(
            username='staff1',
            first_name='Equipo Pastelería',
            email='staff@example.com',
            password='StaffPassword1!',
            is_staff=True,
        )
        cls.encargo_cliente = Encargos.objects.create(
            usuario=cls.cliente_user,
            nombre='Carla Soto',
            correo='carla@example.com',
            fechapedido=timezone.localdate(),
            fecharetiro=timezone.localdate() + timedelta(days=2),
            unidadesApedir=1,
            total=22000,
            producto=cls.producto,
        )
        cls.encargo_otro = Encargos.objects.create(
            usuario=cls.otro_user,
            nombre='Luis Díaz',
            correo='luis@example.com',
            fechapedido=timezone.localdate(),
            fecharetiro=timezone.localdate() + timedelta(days=3),
            unidadesApedir=2,
            total=44000,
            producto=cls.producto,
        )

    def _obtener_tokens(self, username, password):
        response = self.client.post(
            reverse('token_obtain_pair'),
            {'username': username, 'password': password},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def _auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_jwt_obtiene_renueva_y_dura_maximo_30_minutos(self):
        tokens = self._obtener_tokens('cliente1', 'PasswordSegura1!')
        self.assertIn('access', tokens)
        self.assertIn('refresh', tokens)

        token_obj = AccessToken(tokens['access'])
        duracion = token_obj['exp'] - token_obj['iat']
        self.assertLessEqual(duracion, 30 * 60)

        refresh_resp = self.client.post(
            reverse('token_refresh'),
            {'refresh': tokens['refresh']},
            format='json',
        )
        self.assertEqual(refresh_resp.status_code, 200)
        self.assertIn('access', refresh_resp.json())

    def test_rutas_privadas_exigen_token_valido_o_responden_401(self):
        encargos_url = reverse('api_encargos')
        encargo_detalle_url = reverse('api_encargo_detalle', args=[self.encargo_cliente.pk])
        producto_detalle_url = reverse('api_producto_detalle', args=[self.producto.pk])

        self.assertEqual(self.client.get(encargos_url).status_code, 401)
        self.assertEqual(self.client.post(encargos_url, {}, format='json').status_code, 401)
        self.assertEqual(self.client.get(encargo_detalle_url).status_code, 401)
        self.assertEqual(self.client.patch(producto_detalle_url, {'stock': 10}, format='json').status_code, 401)

        token_vencido = AccessToken.for_user(self.cliente_user)
        token_vencido.set_exp(from_time=timezone.now() - timedelta(minutes=35), lifetime=timedelta(minutes=30))
        self._auth(str(token_vencido))
        self.assertEqual(self.client.get(encargos_url).status_code, 401)
        self.assertEqual(self.client.patch(producto_detalle_url, {'stock': 10}, format='json').status_code, 401)

    def test_encargos_propios_y_404_en_encargo_ajeno(self):
        token = self._obtener_tokens('cliente1', 'PasswordSegura1!')['access']
        self._auth(token)

        lista = self.client.get(reverse('api_encargos'))
        self.assertEqual(lista.status_code, 200)
        ids = [item['id'] for item in lista.json()]
        self.assertEqual(ids, [self.encargo_cliente.pk])

        propio = self.client.get(reverse('api_encargo_detalle', args=[self.encargo_cliente.pk]))
        self.assertEqual(propio.status_code, 200)
        self.assertEqual(propio.json()['id'], self.encargo_cliente.pk)

        ajeno = self.client.get(reverse('api_encargo_detalle', args=[self.encargo_otro.pk]))
        self.assertEqual(ajeno.status_code, 404)

    def test_crear_encargo_toma_dueno_del_token_y_descuenta_stock(self):
        token = self._obtener_tokens('cliente1', 'PasswordSegura1!')['access']
        self._auth(token)

        fecha_retiro = (timezone.localdate() + timedelta(days=1)).isoformat()
        response = self.client.post(
            reverse('api_encargos'),
            {
                'producto': self.producto.pk,
                'unidadesApedir': 2,
                'fecharetiro': fecha_retiro,
                'usuario': self.otro_user.pk,
                'nombre': 'Suplantador',
                'correo': 'falso@example.com',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['nombre'], 'Carla Soto')
        self.assertEqual(data['correo'], 'carla@example.com')
        self.assertEqual(data['total'], 44000)

        encargo = Encargos.objects.get(pk=data['id'])
        self.assertEqual(encargo.usuario, self.cliente_user)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 2)

    def test_crear_encargo_invalido_responde_400_con_mensaje_y_no_descuenta_stock(self):
        token = self._obtener_tokens('cliente1', 'PasswordSegura1!')['access']
        self._auth(token)
        url = reverse('api_encargos')
        hoy = timezone.localdate()
        ayer = (hoy - timedelta(days=1)).isoformat()
        manana = (hoy + timedelta(days=1)).isoformat()

        casos = [
            ({'producto': self.producto.pk, 'unidadesApedir': 0, 'fecharetiro': manana}, 'unidadesApedir'),
            ({'producto': self.producto.pk, 'unidadesApedir': 4, 'fecharetiro': manana}, 'unidadesApedir'),
            ({'producto': self.producto.pk, 'unidadesApedir': 1, 'fecharetiro': ayer}, 'fecharetiro'),
            ({'producto': self.agotado.pk, 'unidadesApedir': 1, 'fecharetiro': manana}, 'producto'),
            ({'producto': self.no_disponible.pk, 'unidadesApedir': 1, 'fecharetiro': manana}, 'producto'),
        ]
        for payload, campo in casos:
            with self.subTest(payload=payload):
                resp = self.client.post(url, payload, format='json')
                self.assertEqual(resp.status_code, 400)
                self.assertIn(campo, resp.json())
                self.assertTrue(resp.json()[campo])

        # Exceder stock disponible (producto tiene stock=4, pedimos 3 cuando stock es 2)
        Producto.objects.filter(pk=self.producto.pk).update(stock=2)
        exceso = self.client.post(
            url,
            {'producto': self.producto.pk, 'unidadesApedir': 3, 'fecharetiro': manana},
            format='json',
        )
        self.assertEqual(exceso.status_code, 400)
        self.assertIn('unidadesApedir', exceso.json())

        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 2)
        self.assertEqual(Encargos.objects.count(), 2)

    def test_usuario_no_staff_no_puede_modificar_producto_recibe_403_ni_ver_no_disponible(self):
        token = self._obtener_tokens('cliente1', 'PasswordSegura1!')['access']
        self._auth(token)

        lista = self.client.get(reverse('api_productos'))
        self.assertEqual(lista.status_code, 200)
        self.assertNotIn(self.no_disponible.pk, [item['id'] for item in lista.json()])

        detalle_oculto = self.client.get(reverse('api_producto_detalle', args=[self.no_disponible.pk]))
        self.assertEqual(detalle_oculto.status_code, 404)

        patch_resp = self.client.patch(
            reverse('api_producto_detalle', args=[self.producto.pk]),
            {'stock': 99},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, 403)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 4)

    def test_staff_ve_y_modifica_productos_disponibles_y_no_disponibles(self):
        token = self._obtener_tokens('staff1', 'StaffPassword1!')['access']
        self._auth(token)

        lista = self.client.get(reverse('api_productos'))
        self.assertEqual(lista.status_code, 200)
        self.assertIn(self.no_disponible.pk, [item['id'] for item in lista.json()])

        detalle_oculto = self.client.get(reverse('api_producto_detalle', args=[self.no_disponible.pk]))
        self.assertEqual(detalle_oculto.status_code, 200)
        self.assertFalse(detalle_oculto.json()['disponibleparaventa'])

        mod = self.client.patch(
            reverse('api_producto_detalle', args=[self.no_disponible.pk]),
            {'precio': 25000, 'stock': 12, 'disponibleparaventa': True},
            format='json',
        )
        self.assertEqual(mod.status_code, 200)
        data = mod.json()
        self.assertEqual(data['precio'], 25000)
        self.assertEqual(data['stock'], 12)
        self.assertTrue(data['disponibleparaventa'])

        self.no_disponible.refresh_from_db()
        self.assertEqual(self.no_disponible.precio, 25000)
        self.assertEqual(self.no_disponible.stock, 12)
        self.assertTrue(self.no_disponible.disponibleparaventa)

        invalido = self.client.patch(
            reverse('api_producto_detalle', args=[self.producto.pk]),
            {'stock': -1},
            format='json',
        )
        self.assertEqual(invalido.status_code, 400)

    def test_ninguna_ruta_permite_eliminar_y_encargos_no_se_modifican(self):
        token = self._obtener_tokens('staff1', 'StaffPassword1!')['access']
        self._auth(token)

        rutas = [
            reverse('api_lineas'),
            reverse('api_productos'),
            reverse('api_producto_detalle', args=[self.producto.pk]),
            reverse('api_encargos'),
            reverse('api_encargo_detalle', args=[self.encargo_cliente.pk]),
        ]
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.delete(ruta).status_code, 405)

        token_cliente = self._obtener_tokens('cliente1', 'PasswordSegura1!')['access']
        self._auth(token_cliente)
        encargo_url = reverse('api_encargo_detalle', args=[self.encargo_cliente.pk])
        self.assertEqual(self.client.delete(encargo_url).status_code, 405)
        self.assertEqual(self.client.put(encargo_url, {'unidadesApedir': 3}, format='json').status_code, 405)
        self.assertEqual(self.client.patch(encargo_url, {'unidadesApedir': 3}, format='json').status_code, 405)

        self.encargo_cliente.refresh_from_db()
        self.assertEqual(self.encargo_cliente.unidadesApedir, 1)
