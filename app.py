from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import requests
from config import Config
from datetime import datetime, timedelta
import json

app = Flask(__name__)
app.config.from_object(Config)

# Configuración de sesión
app.permanent_session_lifetime = timedelta(seconds=Config.SESSION_TIMEOUT)

def make_api_request(endpoint, method='GET', data=None, require_auth=False):
    """Función helper para hacer requests a la API"""
    try:
        url = f"{Config.API_BASE_URL}{endpoint}"
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'ngrok-skip-browser-warning': 'true'
        }
        
        # Preparar cookies y headers de sesión
        cookies = {}
        
        if require_auth and 'user_id' in session:
            # Headers de identificación
            headers['X-User-ID'] = str(session['user_id'])
            headers['X-User-Email'] = session.get('user_data', {}).get('email', '')
            
            # Cookie de sesión PHP si existe
            if 'api_session_id' in session:
                cookies['PHPSESSID'] = session['api_session_id']
                headers['X-Session-ID'] = session['api_session_id']
        
        # Debug
        print(f"🔍 API Request: {method} {url}")
        print(f"📤 Headers: {headers}")
        print(f"🍪 Cookies: {cookies}")
        print(f"📝 Data: {data}")
        
        # Hacer el request con cookies
        if method == 'GET':
            response = requests.get(url, headers=headers, cookies=cookies, timeout=10)
        elif method == 'POST':
            response = requests.post(url, json=data, headers=headers, cookies=cookies, timeout=10)
        elif method == 'PUT':
            response = requests.put(url, json=data, headers=headers, cookies=cookies, timeout=10)
        
        print(f"📥 Response Status: {response.status_code}")
        print(f"📋 Response: {response.text}")
        
        return response.json() if response.content else None
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error en API request: {e}")
        return {'success': False, 'message': f'Error de conexión: {str(e)}'}
    

def is_logged_in():
    """Verificar si el usuario está logueado"""
    return 'user_id' in session and 'user_data' in session

def login_required(f):
    """Decorador para rutas que requieren autenticación"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_logged_in():
            flash('Debes iniciar sesión para acceder a esta página', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def process_menus(menus_data):
    """Procesar los menús de la API al formato que espera el template"""
    processed_menus = []
    
    for menu in menus_data:
        menu_item = {
            'id': menu.get('id_menu'),
            'name': menu.get('nombre_menu'),
            'icon': menu.get('icono', 'fas fa-circle'),
            'orden': menu.get('orden', 999)
        }
        
        # Procesar submenús si existen
        submenus = menu.get('submenus', [])
        if submenus:
            menu_item['submenu'] = []
            for submenu in submenus:
                submenu_item = {
                    'id': submenu.get('id_submenu'),
                    'name': submenu.get('nombre_submenu'),
                    'url': '/' + submenu.get('uri_submenu', '#'),
                    'icon': submenu.get('icono', 'fas fa-chevron-right')
                }
                menu_item['submenu'].append(submenu_item)
        else:
            # Si no tiene submenús, es un menú directo
            menu_item['url'] = '/' + menu.get('uri_menu', '#') if menu.get('uri_menu') else '#'
        
        processed_menus.append(menu_item)
    
    # Ordenar por el campo orden
    processed_menus.sort(key=lambda x: x.get('orden', 999))
    
    return processed_menus

@app.route('/')
def index():
    """Página principal - redirige al dashboard si está logueado, sino al login"""
    if is_logged_in():
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Página de login"""
    if request.method == 'POST':
        usuario = request.form.get('usuario', '').strip()
        password = request.form.get('password', '').strip()
        
        # Validaciones del frontend
        if not usuario or not password:
            flash('Usuario y contraseña son requeridos', 'error')
            return render_template('login.html')
        
        # Llamar a la API
        login_data = {
            'usuario': usuario,
            'password': password
        }
        
        api_response = make_api_request('/auth/login', 'POST', login_data)
        
        if api_response and api_response.get('success'):
            # Login exitoso - guardar datos en sesión
            data = api_response.get('data', {})
            user_data = data.get('usuario', {})
            menus_data = data.get('menus', [])
            session_id = data.get('session_id', '')
            
            session.permanent = True
            session['user_id'] = user_data.get('id', usuario)
            session['user_data'] = user_data
            session['usuario'] = usuario
            session['rol'] = user_data.get('rol', 'Usuario')
            session['login_time'] = datetime.now().isoformat()
            session['api_session_id'] = session_id
            
            # Guardar los menús reales de la API
            session['menus'] = process_menus(menus_data)
            
            flash(f'¡Bienvenido, {user_data.get("nombre", usuario)}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            error_msg = api_response.get('message', 'Error en el servidor') if api_response else 'Error de conexión'
            flash(f'Error de autenticación: {error_msg}', 'error')
    
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard principal después del login"""
    return render_template('dashboard.html')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Página de olvido de contraseña"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        
        if not email:
            flash('El email es requerido', 'error')
            return render_template('forgot_password.html')
        
        # Llamar a la API de olvido de contraseña
        forgot_data = {'email': email}
        api_response = make_api_request('/auth/olvido-password', 'POST', forgot_data)
        
        if api_response and api_response.get('success'):
            flash('Se han enviado las instrucciones a tu email', 'success')
            return redirect(url_for('login'))
        else:
            error_msg = api_response.get('message', 'Error en el servidor') if api_response else 'Error de conexión'
            flash(f'Error: {error_msg}', 'error')
    
    return render_template('forgot_password.html')

@app.route('/logout')
def logout():
    """Cerrar sesión"""
    # Opcional: llamar al endpoint de logout de la API
    if is_logged_in():
        make_api_request('/auth/logout', 'POST', require_auth=True)
    
    session.clear()
    flash('Sesión cerrada exitosamente', 'info')
    return redirect(url_for('login'))

@app.route('/api-test')
def api_test():
    """Endpoint para probar la conectividad con la API"""
    api_response = make_api_request('/test')
    return jsonify(api_response)

def handle_submenu_route(submenu, parent_menu):
    """Manejar las rutas de submenús específicos"""
    submenu_name = submenu['name']
    uri_path = submenu['url'].lstrip('/')
    
    # Cambiar contraseña
    if uri_path == 'perfil/password':
        if request.method == 'POST':
            return change_password_post()
        return render_template('change_password.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    # Otras rutas específicas pueden ir aquí
    elif uri_path == 'perfil/datos':
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    elif uri_path == 'perfil/notificaciones':
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    elif uri_path == 'pacientes/historial':
        return patient_history_view(submenu, parent_menu)
    
    elif uri_path == 'citas/especialidad':
        return appointments_specialty_view(submenu, parent_menu)
    
    elif uri_path == 'citas/fecha':
        return appointments_date_view(submenu, parent_menu)
    
    elif uri_path == 'citas/medico':
        return appointments_doctor_view(submenu, parent_menu)
    
    elif uri_path == 'citas/agenda':
    # Mi Agenda puede ser usado tanto por pacientes como por médicos
        return appointments_my_agenda_view(submenu, parent_menu)
    
    elif uri_path == 'citas/agendar':
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    elif uri_path == 'citas/agenda':
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    elif uri_path == 'consultas/triaje':
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    elif uri_path == 'consultas/recetas':
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)
    
    # Para rutas que aún no están implementadas
    else:
        return render_template('coming_soon.html', 
                             current_submenu=submenu, 
                             current_menu=parent_menu)

def change_password_post():
    """Lógica POST para cambio de contraseña"""
    password_actual = request.form.get('password_actual', '').strip()
    password_nueva = request.form.get('password_nueva', '').strip()
    confirmar_password = request.form.get('confirmar_password', '').strip()
    
    # Validaciones
    if not all([password_actual, password_nueva, confirmar_password]):
        flash('Todos los campos son requeridos', 'error')
        return redirect(url_for('dynamic_route', uri_path='perfil/password'))
    
    if password_nueva != confirmar_password:
        flash('Las nuevas contraseñas no coinciden', 'error')
        return redirect(url_for('dynamic_route', uri_path='perfil/password'))
    
    if len(password_nueva) < 6:
        flash('La nueva contraseña debe tener al menos 6 caracteres', 'error')
        return redirect(url_for('dynamic_route', uri_path='perfil/password'))
    
    # Llamar a la API
    change_data = {
        'password_actual': password_actual,
        'password_nueva': password_nueva,
        'confirmar_password': confirmar_password
    }
    
    api_response = make_api_request('/perfil/cambiar-password', 'PUT', change_data, require_auth=True)
    
    if api_response and api_response.get('success'):
        flash('Contraseña actualizada correctamente', 'success')
        return redirect(url_for('dashboard'))
    else:
        error_msg = api_response.get('message', 'Error en el servidor') if api_response else 'Error de conexión'
        flash(f'Error al cambiar contraseña: {error_msg}', 'error')
        return redirect(url_for('dynamic_route', uri_path='perfil/password'))

@app.route('/<path:uri_path>', methods=['GET', 'POST'])
@login_required
def dynamic_route(uri_path):
    """Ruta dinámica para manejar todos los submenús de la API"""
    
    # Verificar si la ruta solicitada existe en los menús del usuario
    user_menus = session.get('menus', [])
    
    # Buscar en todos los submenús
    for menu in user_menus:
        if 'submenu' in menu:
            for submenu in menu['submenu']:
                # Comparar la URL sin la barra inicial
                submenu_path = submenu['url'].lstrip('/')
                if submenu_path == uri_path:
                    # La ruta existe en los menús del usuario
                    return handle_submenu_route(submenu, menu)
    
    # Si no se encuentra la ruta, redirigir al dashboard
    flash('Página no encontrada o no tienes permisos para acceder', 'warning')
    return redirect(url_for('dashboard'))

def appointments_my_agenda_view(submenu, parent_menu):
    """Vista de agenda personal - Funciona para pacientes y médicos"""
    user_role = session.get('rol', '')
    user_id = session.get('user_id', '')
    
    # Debug temporal
    print(f"🔍 appointments_my_agenda_view - User Role: {user_role}, User ID: {user_id}")
    
    # Tanto pacientes como médicos pueden acceder
    if user_role not in ['Paciente', 'Médico']:
        flash(f'Esta funcionalidad es solo para pacientes y médicos. Tu rol actual: {user_role}', 'error')
        return redirect(url_for('dashboard'))
    
    # Determinar qué endpoint usar según el rol
    if user_role == 'Paciente':
        # Para pacientes: ver sus citas como paciente
        print(f"📞 Llamando API (Paciente): /citas/paciente/{user_id}")
        citas_response = make_api_request(f'/citas/paciente/{user_id}', 'GET', require_auth=True)
        template_name = 'appointments_agenda.html'  # Template para pacientes
    
    elif user_role == 'Médico':
        # Para médicos: ver sus citas como médico
        print(f"📞 Llamando API (Médico): /citas/medico/{user_id}")
        citas_response = make_api_request(f'/citas/medico/{user_id}', 'GET', require_auth=True)
        template_name = 'appointments_doctor.html'  # Template para médicos
    
    print(f"📥 API Response: {citas_response}")
    
    citas_data = citas_response.get('data', {}) if citas_response and citas_response.get('success') else None
    
    if not citas_data:
        print(f"❌ No se obtuvieron datos de citas para {user_role} {user_id}")
    
    return render_template(template_name,
                         current_submenu=submenu,
                         current_menu=parent_menu,
                         citas_data=citas_data)

# Context processors para templates
@app.context_processor
def inject_user():
    return {
        'current_user': session.get('user_data', {}),
        'is_logged_in': is_logged_in(),
        'user_role': session.get('rol', ''),
        'user_menus': session.get('menus', [])
    }

#Historial de Pacientes

def patient_history_view(submenu, parent_menu):
    """Vista del historial clínico según el rol del usuario"""
    user_role = session.get('rol', '')
    user_id = session.get('user_id', '')
    
    # Si es paciente, mostrar solo su propio historial
    if user_role == 'Paciente':
        api_response = make_api_request(f'/pacientes/historial-completo/{user_id}', 'GET', require_auth=True)
        
        if api_response and api_response.get('success'):
            patient_data = api_response.get('data', {})
            return render_template('patient_history_detail.html',
                                 current_submenu=submenu,
                                 current_menu=parent_menu,
                                 patient_data=patient_data,
                                 is_own_history=True)
        else:
            flash('Error al obtener tu historial clínico', 'error')
            return redirect(url_for('dashboard'))
    
    # Si es admin, médico o recepcionista, mostrar lista de pacientes
    elif user_role in ['Administrador', 'Médico', 'Recepcionista']:
        # Si se está viendo el historial de un paciente específico
        patient_id = request.args.get('patient_id')
        if patient_id:
            api_response = make_api_request(f'/pacientes/historial-completo/{patient_id}', 'GET', require_auth=True)
            
            if api_response and api_response.get('success'):
                patient_data = api_response.get('data', {})
                return render_template('patient_history_detail.html',
                                     current_submenu=submenu,
                                     current_menu=parent_menu,
                                     patient_data=patient_data,
                                     is_own_history=False)
            else:
                flash('Error al obtener el historial del paciente', 'error')
                return redirect(url_for('dynamic_route', uri_path='pacientes/historial'))
        
        # Mostrar lista de pacientes
        api_response = make_api_request('/pacientes/listar', 'GET', require_auth=True)
        
        if api_response and api_response.get('success'):
            patients_list = api_response.get('data', [])
            return render_template('patient_history_list.html',
                                 current_submenu=submenu,
                                 current_menu=parent_menu,
                                 patients_list=patients_list,
                                 user_role=user_role)
        else:
            flash('Error al obtener la lista de pacientes', 'error')
            return redirect(url_for('dashboard'))
    
    else:
        flash('No tienes permisos para acceder al historial clínico', 'error')
        return redirect(url_for('dashboard'))
    

#Funciones de citas

def appointments_specialty_view(submenu, parent_menu):
    """Vista de búsqueda de citas por especialidad y médico"""
    user_role = session.get('rol', '')
    
    # Solo admin y recepcionista pueden ver esta vista
    if user_role not in ['Administrador', 'Recepcionista']:
        flash('No tienes permisos para acceder a esta funcionalidad', 'error')
        return redirect(url_for('dashboard'))
    
    # Obtener especialidades y médicos para los filtros
    especialidades_response = make_api_request('/especialidades/listar', 'GET', require_auth=True)
    medicos_response = make_api_request('/medicos/listar', 'GET', require_auth=True)
    
    especialidades = especialidades_response.get('data', []) if especialidades_response and especialidades_response.get('success') else []
    medicos = medicos_response.get('data', []) if medicos_response and medicos_response.get('success') else []
    
    # Si hay filtros aplicados, obtener las citas
    citas_data = None
    if request.args.get('especialidad') or request.args.get('medico'):
        especialidad_id = request.args.get('especialidad', '')
        medico_id = request.args.get('medico', '')
        
        # Construir URL del endpoint
        if especialidad_id and medico_id:
            endpoint = f'/citas/especialidad/{especialidad_id}/medico/{medico_id}'
        elif medico_id:
            endpoint = f'/citas/medico/{medico_id}'
        elif especialidad_id:
            endpoint = f'/citas/especialidad/{especialidad_id}'
        else:
            endpoint = '/citas/todas'
        
        citas_response = make_api_request(endpoint, 'GET', require_auth=True)
        citas_data = citas_response.get('data', {}) if citas_response and citas_response.get('success') else None
    
    return render_template('appointments_specialty.html',
                         current_submenu=submenu,
                         current_menu=parent_menu,
                         especialidades=especialidades,
                         medicos=medicos,
                         citas_data=citas_data,
                         filtros={
                             'especialidad': request.args.get('especialidad', ''),
                             'medico': request.args.get('medico', '')
                         })

def appointments_date_view(submenu, parent_menu):
    """Vista de consulta de citas por rango de fechas"""
    user_role = session.get('rol', '')
    
    # Todos los roles pueden acceder, pero verán datos diferentes
    if user_role not in ['Administrador', 'Médico', 'Recepcionista', 'Paciente']:
        flash('No tienes permisos para acceder a esta funcionalidad', 'error')
        return redirect(url_for('dashboard'))
    
    # Si hay filtros de fecha aplicados, obtener las citas
    citas_data = None
    if request.args.get('fecha_inicio') and request.args.get('fecha_fin'):
        fecha_inicio = request.args.get('fecha_inicio')
        fecha_fin = request.args.get('fecha_fin')
        
        # Parámetros para la consulta
        params = f"?inicio={fecha_inicio}&fin={fecha_fin}"
        
        # Agregar filtros adicionales según el rol
        if user_role in ['Administrador', 'Recepcionista']:
            # Pueden filtrar por médico o especialidad
            if request.args.get('medico'):
                params += f"&medico={request.args.get('medico')}"
            if request.args.get('especialidad'):
                params += f"&especialidad={request.args.get('especialidad')}"
        elif user_role == 'Médico':
            # Solo sus propias citas
            params += f"&medico={session.get('user_id')}"
        elif user_role == 'Paciente':
            # Solo sus propias citas
            params += f"&paciente={session.get('user_id')}"
        
        citas_response = make_api_request(f'/citas/fechas{params}', 'GET', require_auth=True)
        citas_data = citas_response.get('data', {}) if citas_response and citas_response.get('success') else None
    
    # Obtener listas para filtros (solo para admin y recepcionista)
    especialidades = []
    medicos = []
    if user_role in ['Administrador', 'Recepcionista']:
        especialidades_response = make_api_request('/especialidades/listar', 'GET', require_auth=True)
        medicos_response = make_api_request('/medicos/listar', 'GET', require_auth=True)
        
        especialidades = especialidades_response.get('data', []) if especialidades_response and especialidades_response.get('success') else []
        medicos = medicos_response.get('data', []) if medicos_response and medicos_response.get('success') else []
    
    return render_template('appointments_date.html',
                         current_submenu=submenu,
                         current_menu=parent_menu,
                         especialidades=especialidades,
                         medicos=medicos,
                         citas_data=citas_data,
                         user_role=user_role,
                         filtros={
                             'fecha_inicio': request.args.get('fecha_inicio', ''),
                             'fecha_fin': request.args.get('fecha_fin', ''),
                             'especialidad': request.args.get('especialidad', ''),
                             'medico': request.args.get('medico', '')
                         })

def appointments_doctor_view(submenu, parent_menu):
    """Vista de citas del médico (solo para médicos)"""
    user_role = session.get('rol', '')
    user_id = session.get('user_id', '')
    
    # Debug temporal
    print(f"🔍 appointments_doctor_view - User Role: {user_role}, User ID: {user_id}")
    
    # Solo médicos pueden acceder
    if user_role != 'Médico':
        print(f"❌ Acceso denegado. Rol esperado: Médico, Rol actual: {user_role}")
        flash(f'Esta funcionalidad es solo para médicos. Tu rol actual: {user_role}', 'error')
        return redirect(url_for('dashboard'))
    
    # Obtener las citas del médico
    print(f"📞 Llamando API: /citas/medico/{user_id}")
    citas_response = make_api_request(f'/citas/medico/{user_id}', 'GET', require_auth=True)
    print(f"📥 API Response: {citas_response}")
    
    citas_data = citas_response.get('data', {}) if citas_response and citas_response.get('success') else None
    
    return render_template('appointments_doctor.html',
                         current_submenu=submenu,
                         current_menu=parent_menu,
                         citas_data=citas_data)

def appointments_agenda_view(submenu, parent_menu):
    """Vista de agenda personal (para pacientes y médicos)"""
    user_role = session.get('rol', '')
    user_id = session.get('user_id', '')
    
    print(f"🔍 appointments_agenda_view - User Role: {user_role}, User ID: {user_id}")
    
    if user_role not in ['Paciente', 'Médico']:
        flash(f'Esta funcionalidad es para pacientes y médicos. Tu rol actual: {user_role}', 'error')
        return redirect(url_for('dashboard'))
    
    # Verificar si hay filtros de fecha
    fecha_inicio = request.args.get('fecha_inicio')
    fecha_fin = request.args.get('fecha_fin')
    
    if fecha_inicio and fecha_fin:
        # USAR EL NUEVO ENDPOINT POST CON JSON
        filtro_data = {
            'fecha_inicio': fecha_inicio,
            'fecha_fin': fecha_fin
        }
        
        print(f"📞 Llamando API con JSON: /citas/fechas")
        print(f"📝 Datos JSON: {filtro_data}")
        
        # Usar POST con JSON en lugar de GET con query params
        citas_response = make_api_request('/citas/fechas', 'POST', filtro_data, require_auth=True)
        
        if citas_response and citas_response.get('success'):
            api_data = citas_response.get('data', {})
            citas_data = {
                'citas': api_data.get('todas_las_citas', []),
                'estadisticas': api_data.get('estadisticas', {})
            }
        else:
            citas_data = None
    else:
        # Sin fechas, usar endpoints originales
        if user_role == 'Paciente':
            citas_response = make_api_request(f'/citas/paciente/{user_id}', 'GET', require_auth=True)
        else:
            citas_response = make_api_request(f'/citas/medico/{user_id}', 'GET', require_auth=True)
        
        citas_data = citas_response.get('data', {}) if citas_response and citas_response.get('success') else None
    
    template_name = 'appointments_agenda.html' if user_role == 'Paciente' else 'appointments_doctor.html'
    
    return render_template(template_name,
                         current_submenu=submenu,
                         current_menu=parent_menu,
                         citas_data=citas_data,
                         fecha_inicio=fecha_inicio,
                         fecha_fin=fecha_fin)
    

    
@app.route('/api/buscar-paciente-cedula/<cedula>')
@login_required
def buscar_paciente_cedula(cedula):
    """API endpoint para búsqueda de paciente por cédula (AJAX)"""
    user_role = session.get('rol', '')
    
    # Solo admin, médico y recepcionista pueden buscar
    if user_role not in ['Administrador', 'Médico', 'Recepcionista']:
        return jsonify({'success': False, 'message': 'No tienes permisos'})
    
    api_response = make_api_request(f'/pacientes/buscar-cedula/{cedula}', 'GET', require_auth=True)
    return jsonify(api_response)

@app.context_processor
def inject_datetime():
    return {
        'now': datetime.now()
    }

if __name__ == '__main__':
    app.run(debug=True, port=5000)