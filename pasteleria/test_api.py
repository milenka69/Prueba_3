import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Linea, Producto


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
                self.assertEqual(respuesta_prod.status_code, 405)

        self.assertEqual(Linea.objects.count(), 2)
        self.assertEqual(Producto.objects.count(), 4)
        self.torta.refresh_from_db()
        self.assertEqual(self.torta.precio, 20000)
