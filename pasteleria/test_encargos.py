from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Encargos, Linea, Producto

User = get_user_model()


class EncargoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        linea = Linea.objects.create(nombre='Tortas')
        cls.producto = Producto.objects.create(
            Linea=linea, nombre='Torta', descripcion='Chocolate',
            porciones=8, stock=10, precio=15000, disponibleparaventa=True,
        )
        cls.usuario = User.objects.create_user(
            username='cliente',
            first_name='Ana Pérez',
            email='ana@example.com',
            password='PasswordSegura99!',
        )

    def setUp(self):
        self.detalle_url = reverse('detalle', args=[self.producto.pk])
        self.url = reverse('encargar', args=[self.producto.pk])
        self.login_url = reverse('inicio_sesion')
        self.datos = {
            'fecharetiro': timezone.localdate().strftime('%d/%m/%Y'),
            'unidadesApedir': 1,
        }

    def test_encargar_sin_sesion_redirige_a_inicio_sesion(self):
        detalle = self.client.get(self.detalle_url)
        self.assertEqual(detalle.status_code, 200)
        self.assertContains(detalle, f'href="{self.url}"')
        self.assertContains(detalle, '>Encargar</a>')

        respuesta_get = self.client.get(self.url)
        self.assertRedirects(respuesta_get, f'{self.login_url}?next={self.url}')

        respuesta_post = self.client.post(self.url, self.datos)
        self.assertRedirects(respuesta_post, f'{self.login_url}?next={self.url}')
        self.assertEqual(Encargos.objects.count(), 0)

    def test_iniciar_sesion_tras_intentar_encargar_vuelve_al_producto(self):
        intento = self.client.get(self.url, follow=True)
        login_con_next = f'{self.login_url}?next={self.url}'
        self.assertRedirects(intento, login_con_next)
        self.assertContains(intento, f'name="next" value="{self.url}"')

        fallo = self.client.post(self.login_url, {
            'username': 'cliente',
            'email': 'ana@example.com',
            'password': 'clave-incorrecta',
            'next': self.url,
        })
        self.assertEqual(fallo.status_code, 200)
        self.assertContains(fallo, f'name="next" value="{self.url}"')

        exito = self.client.post(self.login_url, {
            'username': 'cliente',
            'email': 'ana@example.com',
            'password': 'PasswordSegura99!',
            'next': self.url,
        }, follow=True)
        self.assertRedirects(exito, self.url)
        self.assertContains(exito, self.producto.nombre)
        self.assertContains(exito, 'name="fecharetiro"')

    def test_inicio_sesion_ignora_next_externo(self):
        response = self.client.post(self.login_url, {
            'username': 'cliente',
            'email': 'ana@example.com',
            'password': 'PasswordSegura99!',
            'next': 'https://evil.example.com/phishing',
        })
        self.assertRedirects(response, reverse('catalogo'))

    def test_formulario_autenticado(self):
        self.client.force_login(self.usuario)
        detalle = self.client.get(self.detalle_url)
        self.assertContains(detalle, f'href="{self.url}"')
        self.assertContains(detalle, '>Encargar</a>')
        self.assertNotContains(detalle, 'name="fecharetiro"')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="fecharetiro"')
        self.assertContains(response, 'name="unidadesApedir"')
        self.assertNotContains(response, 'name="nombre"')
        self.assertNotContains(response, 'name="correo"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'Dia/Mes/Año')
        self.assertEqual(Encargos.objects.count(), 0)

    def test_encargos_validos_con_sesion(self):
        self.client.force_login(self.usuario)
        for unidades, dias in [(1, 0), (3, 1)]:
            with self.subTest(unidades=unidades, dias=dias):
                datos = dict(
                    self.datos,
                    unidadesApedir=unidades,
                    fecharetiro=(timezone.localdate() + timedelta(days=dias)).strftime('%d/%m/%Y'),
                    nombre='Otro Nombre',
                    correo='otro@example.com',
                )
                response = self.client.post(self.url, datos, follow=True)
                self.assertRedirects(response, reverse('comprobante', args=[Encargos.objects.latest('pk').pk]))
                self.assertContains(response, 'Tu encargo fue registrado correctamente.')
                encargo = Encargos.objects.latest('pk')
                self.assertEqual(encargo.usuario, self.usuario)
                self.assertEqual(encargo.producto, self.producto)
                self.assertEqual(encargo.fechapedido, timezone.localdate())
                self.assertEqual(encargo.fecharetiro.strftime('%d/%m/%Y'), datos['fecharetiro'])
                self.assertEqual(encargo.unidadesApedir, unidades)
                self.assertEqual(encargo.nombre, self.usuario.first_name)
                self.assertEqual(encargo.correo, self.usuario.email)
        self.assertEqual(Encargos.objects.count(), 2)
        self.client.get(self.url)
        self.assertEqual(Encargos.objects.count(), 2)

    def test_datos_invalidos_muestran_error_y_no_guardan(self):
        self.client.force_login(self.usuario)
        casos = [
            ('unidadesApedir', '0'), ('unidadesApedir', '4'),
            ('unidadesApedir', '1.5'), ('unidadesApedir', 'abc'),
            ('fecharetiro', (timezone.localdate() - timedelta(days=1)).strftime('%d/%m/%Y')),
            ('fecharetiro', '31/02/2027'),
            ('fecharetiro', timezone.localdate().isoformat()),
            ('fecharetiro', 'fecha-invalida'), ('fecharetiro', ''),
        ]
        for campo, valor in casos:
            with self.subTest(campo=campo, valor=valor):
                response = self.client.post(self.url, dict(self.datos, **{campo: valor}))
                self.assertEqual(response.status_code, 200)
                self.assertIn(campo, response.context['form'].errors)
                self.assertContains(response, 'errorlist')
                contenido = response.content.decode()
                self.assertLess(
                    contenido.index(f'id="id_{campo}"'),
                    contenido.index(f'id="id_{campo}_error"'),
                )
                self.assertEqual(Encargos.objects.count(), 0)

    def test_fecha_conserva_dia_y_mes_al_mostrar_error(self):
        self.client.force_login(self.usuario)
        datos = dict(self.datos, fecharetiro='05/06/2030', unidadesApedir='0')
        response = self.client.post(self.url, datos)
        self.assertContains(response, 'value="05/06/2030"')
        self.assertEqual(response.context['form'].cleaned_data['fecharetiro'].day, 5)
        self.assertEqual(response.context['form'].cleaned_data['fecharetiro'].month, 6)
        self.assertEqual(Encargos.objects.count(), 0)

    def test_comprobante_conserva_total_y_recarga_no_modifica_encargo_ni_stock(self):
        self.client.force_login(self.usuario)
        response = self.client.post(self.url, dict(self.datos, unidadesApedir=2))
        encargo = Encargos.objects.get()
        self.assertRedirects(response, reverse('comprobante', args=[encargo.pk]))
        self.assertEqual(encargo.total, 30000)
        self.assertIsNotNone(encargo.fecha_hora)
        Producto.objects.filter(pk=self.producto.pk).update(precio=20000)
        for _ in range(2):
            comprobante = self.client.get(response.url)
            self.assertContains(comprobante, '$30.000 CLP')
            self.assertContains(comprobante, self.usuario.first_name)
            self.assertContains(comprobante, self.usuario.email)
            self.assertContains(comprobante, 'Torta')
            self.assertEqual(comprobante.context['encargo'].pk, encargo.pk)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 8)
        self.assertEqual(Encargos.objects.count(), 1)

    def test_stock_insuficiente_muestra_error_sin_guardar(self):
        self.client.force_login(self.usuario)
        Producto.objects.filter(pk=self.producto.pk).update(stock=1)
        response = self.client.post(self.url, dict(self.datos, unidadesApedir=2))
        self.assertContains(response, 'Quedan 1 unidades en stock.')
        self.assertEqual(Encargos.objects.count(), 0)

    def test_producto_no_disponible_no_admite_encargos(self):
        self.client.force_login(self.usuario)
        self.producto.disponibleparaventa = False
        self.producto.save()
        response = self.client.post(self.url, self.datos)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Encargos.objects.count(), 0)
