from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from .models import Encargos

User = get_user_model()


class RegistroForm(UserCreationForm):
    """Formulario público de registro de cuentas de usuario."""

    first_name = forms.CharField(
        label='Nombre',
        max_length=150,
        required=True,
    )
    email = forms.EmailField(
        label='Correo electrónico',
        max_length=254,
        required=True,
        error_messages={'invalid': 'Ingresa un correo electrónico válido.'},
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'email', 'password1', 'password2')
        labels = {
            'username': 'Nombre de usuario',
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'Ya existe una cuenta registrada con este correo electrónico.'
            )
        return email

class InicioSesionForm(forms.Form):
    """Formulario de inicio de sesión de usuario."""

    username = forms.CharField(
        label='Nombre de usuario',
        max_length=150,
        required=True,
    )
    email = forms.EmailField(
        label='Correo electrónico',
        max_length=254,
        required=True,
        error_messages={'invalid': 'Ingresa un correo electrónico válido.'},
    )
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput,
        required=True,
    )

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        email = cleaned_data.get('email')
        password = cleaned_data.get('password')

        if username and email and password:
            try:
                user = User.objects.get(username=username, email=email)
            except User.DoesNotExist:
                raise forms.ValidationError(
                    'Nombre de usuario o correo electrónico incorrectos.'
                )
            if not user.check_password(password):
                raise forms.ValidationError('Contraseña incorrecta.')

        return cleaned_data

class EncargoForm(forms.ModelForm):
    fecharetiro = forms.DateField(
        label='Fecha de retiro', input_formats=['%d/%m/%Y'],
        widget=forms.DateInput(format='%d/%m/%Y', attrs={
            'placeholder': 'Dia/Mes/Año', 'maxlength': '10', 'inputmode': 'numeric',
        }),
        error_messages={'invalid': 'Ingresa una fecha válida por ejemplo: 22/11/2026.'},
    )
    unidadesApedir = forms.IntegerField(
        label='Cantidad de unidades', min_value=1, max_value=3,
        error_messages={
            'invalid': 'Ingresa una cantidad válida entre 1 y 3 unidades.',
            'min_value': 'La cantidad debe estar entre 1 y 3 unidades.',
            'max_value': 'La cantidad debe estar entre 1 y 3 unidades.',
        },
    )

    class Meta:
        model = Encargos
        fields = ['nombre', 'correo', 'fecharetiro', 'unidadesApedir']
        labels = {'nombre': 'Nombre', 'correo': 'Correo electrónico',
                  'fecharetiro': 'Fecha de retiro'}
        error_messages = {
            'correo': {'invalid': 'Ingresa un correo electrónico válido.'},
        }
    def clean_fecharetiro(self):
        fecha = self.cleaned_data['fecharetiro']
        if fecha < timezone.localdate():
            raise forms.ValidationError('La fecha de retiro no puede ser anterior al día de hoy.')
        return fecha
