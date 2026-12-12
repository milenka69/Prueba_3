from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Linea, Producto

User = get_user_model()


class RegistroTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        linea = Linea.objects.create(nombre='Tortas')
        cls.producto = Producto.objects.create(
            Linea=linea,
            nombre='Torta Tres Leches',
            descripcion='Bizcocho tradicional',
            porciones=10,
            stock=5,
            precio=18000,
            disponibleparaventa=True,
        )

    def setUp(self):
        self.url = reverse('registro')
        self.datos_validos = {
            'username': 'anaperez',
            'first_name': 'Ana Pérez',
            'email': 'ana@example.com',
            'password1': 'Pasteleria2026!',
            'password2': 'Pasteleria2026!',
        }

    def test_catalogo_y_detalle_siguen_publicos_sin_menu_de_sesion(self):
        catalogo = self.client.get(reverse('catalogo'))
        detalle = self.client.get(reverse('detalle', args=[self.producto.pk]))

        for response in (catalogo, detalle):
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, f'href="{self.url}"')
            self.assertContains(response, 'Crear cuenta')
            self.assertNotContains(response, 'Iniciar sesión')
            self.assertNotContains(response, 'Cerrar sesión')

        self.assertContains(catalogo, self.producto.nombre)
        self.assertContains(detalle, self.producto.descripcion)

    def test_formulario_registro_publico_muestra_campos_requeridos(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        for campo in ('username', 'first_name', 'email', 'password1', 'password2'):
            self.assertContains(response, f'name="{campo}"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertNotContains(response, 'Iniciar sesión')
        self.assertNotContains(response, 'Cerrar sesión')

    def test_crea_cuenta_valida_sin_sesion(self):
        response = self.client.post(self.url, self.datos_validos, follow=True)
        self.assertRedirects(response, reverse('catalogo'))
        self.assertContains(response, 'Tu cuenta fue creada correctamente.')

        usuario = User.objects.get(username='anaperez')
        self.assertEqual(usuario.first_name, 'Ana Pérez')
        self.assertEqual(usuario.email, 'ana@example.com')
        self.assertTrue(usuario.check_password('Pasteleria2026!'))
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)

    def test_correo_es_obligatorio_y_valido(self):
        for correo in ('', '   ', 'correo-invalido'):
            with self.subTest(correo=correo):
                datos = dict(self.datos_validos, email=correo)
                response = self.client.post(self.url, datos)
                self.assertEqual(response.status_code, 200)
                self.assertIn('email', response.context['form'].errors)
                self.assertEqual(User.objects.count(), 0)

    def test_correo_no_se_puede_repetir_entre_cuentas(self):
        User.objects.create_user(
            username='otra',
            first_name='Otra Persona',
            email='ana@example.com',
            password='PasswordSegura99!',
        )

        for correo_repetido in ('ana@example.com', 'ANA@EXAMPLE.COM', ' Ana@Example.com '):
            with self.subTest(correo=correo_repetido):
                datos = dict(self.datos_validos, email=correo_repetido)
                response = self.client.post(self.url, datos)
                self.assertEqual(response.status_code, 200)
                self.assertIn('email', response.context['form'].errors)
                self.assertContains(
                    response,
                    'Ya existe una cuenta registrada con este correo electrónico.',
                )
                self.assertEqual(User.objects.count(), 1)

    def test_rechaza_datos_invalidos_sin_crear_cuenta(self):
        User.objects.create_user(
            username='existente',
            first_name='Usuario Existente',
            email='existente@example.com',
            password='PasswordSegura99!',
        )
        casos = [
            ('username', ''),
            ('username', 'EXISTENTE'),
            ('first_name', ''),
            ('first_name', '   '),
            ('password2', 'OtraClave2026!'),
            ('password1', '123'),
        ]
        for campo, valor in casos:
            with self.subTest(campo=campo, valor=valor):
                datos = dict(self.datos_validos, **{campo: valor})
                response = self.client.post(self.url, datos)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
                self.assertEqual(User.objects.count(), 1)
