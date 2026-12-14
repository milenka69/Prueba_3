from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.db import transaction
from django.views.decorators.http import require_safe

from .forms import EncargoForm, RegistroForm, InicioSesionForm
from .models import Encargos, Linea, Producto


def catalogo(request):
    nombre = request.GET.get('nombre', '').strip()
    linea_id = request.GET.get('linea', '').strip()
    productos = Producto.objects.filter(
        disponibleparaventa=True
    )
    if nombre:
        productos = productos.filter(nombre__icontains=nombre)
    if linea_id:
        if linea_id.isdecimal():
            productos = productos.filter(Linea_id=int(linea_id))
        else:
            productos = productos.none()
    productos = productos.select_related('Linea').only(
        'id', 'nombre', 'imagen', 'stock', 'precio', 'Linea__nombre'
    ).order_by('nombre')
    lineas = Linea.objects.order_by('nombre')
    return render(request, 'index.html', {
        'productos': productos,
        'lineas': lineas,
        'nombre_buscado': nombre,
        'linea_seleccionada': linea_id,
        'filtros_aplicados': bool(nombre or linea_id),
    })

def detalle(request, producto_id):
    producto = get_object_or_404(
        Producto, id=producto_id, disponibleparaventa=True
    )
    return render(request, 'detalle.html', {'producto': producto})


@login_required
def encargar(request, producto_id):
    producto = get_object_or_404(
        Producto,
        id=producto_id,
        disponibleparaventa=True
    )
    form = EncargoForm(request.POST if request.method == 'POST' else None)

    if request.method == 'POST' and form.is_valid():
        cantidad = form.cleaned_data['unidadesApedir']

        with transaction.atomic():
            producto = get_object_or_404(
                Producto.objects.select_for_update(), 
                id=producto_id, 
                disponibleparaventa=True
                )

            if cantidad > producto.stock:
                form.add_error('unidadesApedir', f'La cantidad solicitada excede el stock disponible. Quedan {producto.stock} unidades en stock.')

            else:
                encargo = form.save(commit=False)
                encargo.usuario = request.user
                encargo.nombre = request.user.get_full_name().strip() or request.user.username
                encargo.correo = request.user.email
                encargo.producto = producto
                encargo.fechapedido = timezone.localdate()
                encargo.total = producto.precio * cantidad
                encargo.save()

                producto.stock -= cantidad
                producto.save()

                messages.success(request, 'Tu encargo fue registrado correctamente.')
                return redirect('comprobante', encargo_id=encargo.pk)

    return render(request, 'encargo.html', {
        'producto': producto,
        'form': form
    })

@login_required
@require_safe
def comprobante(request, encargo_id):
    encargo = get_object_or_404(
        Encargos.objects.select_related('producto'), pk=encargo_id, usuario=request.user
    )
    total = encargo.total
    if total is None:
        total = encargo.producto.precio * encargo.unidadesApedir
    return render(request, 'comprobante.html', {'encargo': encargo, 'total': total})


def registro(request):
    """Permite a cualquier visitante crear una cuenta sin iniciar sesión."""
    form = RegistroForm(request.POST if request.method == 'POST' else None)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Tu cuenta fue creada correctamente.')
        return redirect('catalogo')

    return render(request, 'registro.html', {'form': form})

def inicio_sesion(request):
    """Permite a cualquier visitante iniciar sesión en su cuenta."""
    next_url = request.POST.get('next') or request.GET.get('next', '')
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = ''

    form = InicioSesionForm(request.POST if request.method == 'POST' else None)

    if request.method == 'POST' and form.is_valid():
        username = form.cleaned_data['username']
        email = form.cleaned_data['email']
        password = form.cleaned_data['password']

        user = authenticate(request, username=username, email=email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, 'Has iniciado sesión correctamente.')
            return redirect(next_url or 'catalogo')
        else:
            form.add_error(None, 'Nombre de usuario, correo electrónico o contraseña incorrectos.')

    return render(request, 'inicio_sesion.html', {'form': form, 'next': next_url})

def cerrar_sesion(request):
    """Permite a un usuario autenticado cerrar sesión."""
    logout(request)
    messages.success(request, 'Has cerrado sesión correctamente.')
    return redirect('catalogo')

@login_required
@require_safe
def mis_encargos(request):
    """Permite a un usuario autenticado ver sus encargos realizados."""
    encargos = Encargos.objects.filter(usuario=request.user).select_related('producto').order_by('-fechapedido')
    for encargo in encargos:
        if encargo.total is None:
            encargo.total_mostrado = encargo.producto.precio * encargo.unidadesApedir
        else:
            encargo.total_mostrado = encargo.total

    return render(request, 'mis_encargos.html', {'encargos': encargos})