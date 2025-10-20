from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import re
app = Flask(__name__)

# --------------------------
# CONFIGURACIÓN DE POSTGRES
# --------------------------
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:2907@localhost:5432/parqueadero'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class TipoDocumento(db.Model):
    __tablename__ = 'tipos_documento'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    usuarios = db.relationship('Usuario', backref='tipo_documento', lazy=True)


class TipoVehiculo(db.Model):
    __tablename__ = 'tipos_vehiculo'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(20), unique=True, nullable=False)

    vehiculos = db.relationship('Vehiculo', backref='tipo_vehiculo_ref', lazy=True)


class Usuario(db.Model):
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    tipo_documento_id = db.Column(db.Integer, db.ForeignKey('tipos_documento.id'), nullable=False)
    numero_identificacion = db.Column(db.String(20), unique=True, nullable=False)
    saldo = db.Column(db.Float, default=0.0)



class Vehiculo(db.Model):
    __tablename__ = 'vehiculos'
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    placa = db.Column(db.String(20), unique=True, nullable=False)
    tipo_vehiculo_id = db.Column(db.Integer, db.ForeignKey('tipos_vehiculo.id'), nullable=False)

 #  Relaciones
    usuario = db.relationship("Usuario", backref="vehiculos", lazy=True)
    

class Espacio(db.Model):
    __tablename__ = 'espacios'
    id = db.Column(db.Integer, primary_key=True)
    tipo_vehiculo_id = db.Column(db.Integer, db.ForeignKey('tipos_vehiculo.id'), nullable=False)
    estado = db.Column(db.Boolean, default=False)  # False = libre, True = ocupado
    vehiculo_id = db.Column(db.Integer, db.ForeignKey('vehiculos.id'), nullable=True)

    from datetime import datetime

class Registro(db.Model):
    __tablename__ = 'registros'
    id = db.Column(db.Integer, primary_key=True)
    vehiculo_id = db.Column(db.Integer, db.ForeignKey('vehiculos.id'), nullable=False)
    espacio_id = db.Column(db.Integer, db.ForeignKey('espacios.id'), nullable=False)
    hora_ingreso = db.Column(db.DateTime, nullable=False)
    hora_salida = db.Column(db.DateTime, nullable=True)
    tiempo_duracion = db.Column(db.Float, nullable=True)  # en horas
    total_pago = db.Column(db.Float, nullable=True)

    #  Relaciones
    vehiculo = db.relationship("Vehiculo", backref="registros", lazy=True)
    espacio = db.relationship("Espacio", backref="registros", lazy=True)

class VehiculoNoRegistradoError(Exception):
    """Excepción personalizada para vehículos no registrados"""
    pass
class Tarifa(db.Model):
    __tablename__ = 'tarifas'
    id = db.Column(db.Integer, primary_key=True)
    tipo_vehiculo_id = db.Column(db.Integer, db.ForeignKey('tipos_vehiculo.id'), nullable=False)
    tarifa_hora = db.Column(db.Float, nullable=False)

class Recarga(db.Model):
    __tablename__ = 'recargas'
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    saldo_anterior = db.Column(db.Float, nullable=True)
    monto_recargado = db.Column(db.Float, nullable=False)
    saldo_final = db.Column(db.Float, nullable=True)
    referencia = db.Column(db.String(50), nullable=True)
    fecha_recarga = db.Column(db.DateTime, default=datetime.now)

# Crear tablas si no existen
with app.app_context():
    db.create_all()

# --------------------------
# ENDPOINTS
# --------------------------

# Registrar usuario

@app.route('/usuarios', methods=['POST'])
def registrar_usuario():
    try:
        data = request.get_json()
        nombre = data.get("nombre")
        tipo_doc = data.get("tipo_documento")   # CC, TI, PAS, NIT
        numero_id = data.get("numero_identificacion")
        saldo = data.get("saldo", 0.0)

        if not nombre or not tipo_doc or not numero_id:
            return jsonify({"message": "Faltan datos requeridos"}), 400
        
        # -------------------------------
        # VALIDAR SALDO INICIAL
        # -------------------------------
        try:
            saldo = float(saldo)
        except:
            return jsonify({"message": "El saldo debe ser un número válido"}), 400

        if saldo < 5000:
            return jsonify({"message": "El saldo inicial no puede ser menor a 5000"}), 400

        # Validar nombre solo letras y espacios
        if not re.match(r'^[A-Za-zÁÉÍÓÚáéíóúÑñ\s]+$', nombre):
            return jsonify({"message": "El nombre solo puede contener letras y espacios"}), 400

        # Buscar el tipo de documento en la BD
        tipo_doc = tipo_doc.upper().strip()
        tipo_doc_obj = TipoDocumento.query.filter_by(nombre=tipo_doc).first()
        if not tipo_doc_obj:
            return jsonify({"message": "Tipo de documento no válido. Use CC, PAS, TI o NIT"}), 400

        # -------------------------------
        # VALIDACIONES SEGÚN EL DOCUMENTO
        # -------------------------------
        if tipo_doc == "CC":  # Cédula 8-10 números
            if not re.fullmatch(r'^\d{8,10}$', numero_id):
                return jsonify({"message": "La cédula debe tener entre 8 y 10 números"}), 400

        elif tipo_doc == "PAS":  # Pasaporte 2 letras + 6 números
            if not re.fullmatch(r'^[A-Za-z]{2}\d{6}$', numero_id):
                return jsonify({"message": "El pasaporte debe tener 2 letras seguidas de 6 números"}), 400

        elif tipo_doc == "TI":  # Tarjeta de Identidad 10 números
            if not re.fullmatch(r'^\d{10}$', numero_id):
                return jsonify({"message": "La tarjeta de identidad debe tener 10 números"}), 400

        elif tipo_doc == "NIT":  # NIT 9 números + guion + 1 número
            if not re.fullmatch(r'^\d{9}-\d{1}$', numero_id):
                return jsonify({"message": "El NIT debe tener 9 números, guion y 1 número (ej: 123456789-0)"}), 400

        # -------------------------------
        # VALIDAR DUPLICADOS
        # -------------------------------
        if Usuario.query.filter_by(nombre=nombre.strip()).first():
            return jsonify({"message": "El nombre ya está registrado"}), 400

        if Usuario.query.filter_by(numero_identificacion=numero_id).first():
            return jsonify({"message": "Número de identificación ya existe"}), 400

        # -------------------------------
        # CREAR USUARIO (guardando el ID real del tipo_doc)
        # -------------------------------
        nuevo = Usuario(
            nombre=nombre.strip(),
            tipo_documento_id=tipo_doc_obj.id,  # 👈 Guardamos el id (1,2,3,4)
            numero_identificacion=numero_id,
            saldo=saldo
        )
        db.session.add(nuevo)
        db.session.commit()

        return jsonify({
            "message": f"Usuario {nombre.strip()} registrado exitosamente",
            "usuario_id": nuevo.id
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Error inesperado: {str(e)}"}), 500

# Registrar vehículo
@app.route('/vehiculos', methods=['POST'])
def registrar_vehiculo():
    try:
        data = request.get_json()
        placa = data.get("placa")
        tipo_vehiculo_id = data.get("tipo_vehiculo_id")
        numero_identificacion = data.get("numero_identificacion")  # 👈 ahora usamos documento

        if not placa or not tipo_vehiculo_id or not numero_identificacion:
            return jsonify({"message": "Faltan datos requeridos"}), 400

        # Validar usuario por documento
        usuario = Usuario.query.filter_by(numero_identificacion=numero_identificacion).first()
        if not usuario:
            return jsonify({"message": "Usuario no encontrado con ese documento"}), 404

        # Validar tipo de vehículo
        if not TipoVehiculo.query.get(tipo_vehiculo_id):
            return jsonify({"message": "Tipo de vehículo no válido"}), 400

        # Validar placa según tipo de vehículo
        if tipo_vehiculo_id == 1:  # Carro
            if not re.fullmatch(r'^[A-Z]{3}[0-9]{3}$', placa):
                return jsonify({"message": "Placa inválida. Formato carro: 3 letras mayúsculas + 3 números (Ej: ABC123)"}), 400
        elif tipo_vehiculo_id == 2:  # Moto
            if not re.fullmatch(r'^[A-Z]{3}[0-9]{2}[A-Z]$', placa):
                return jsonify({"message": "Placa inválida. Formato moto: 3 letras mayúsculas + 2 números + 1 letra mayúscula (Ej: ABC12D)"}), 400
        else:
            return jsonify({"message": "Tipo de vehículo no soportado"}), 400

        # Validar placa única
        if Vehiculo.query.filter_by(placa=placa).first():
            return jsonify({"message": "La placa ya está registrada"}), 400

        # Registrar vehículo
        nuevo = Vehiculo(
            placa=placa,
            tipo_vehiculo_id=tipo_vehiculo_id,
            usuario_id=usuario.id
        )
        db.session.add(nuevo)
        db.session.commit()

        return jsonify({
            "message": f"Vehículo {placa} registrado exitosamente",
            "usuario": usuario.nombre,
            "documento": usuario.numero_identificacion
        }), 201

    except Exception as e:
        return jsonify({"message": f"Error inesperado: {str(e)}"}), 500


#Asignar espacio
@app.route('/parqueadero/asignar', methods=['POST'])
def asignar():
    data = request.get_json()
    placa = data.get("placa")

    if not placa:
        return {"message": "Debe enviar la placa del vehículo"}, 400

    return asignar_espacio(placa)


def asignar_espacio(placa):
    # Buscar vehículo
    vehiculo = Vehiculo.query.filter_by(placa=placa).first()
    if not vehiculo:
        return {"message": f"Vehículo con placa {placa} no existe"}, 404

    # Verificar si ya está en un espacio ocupado
    espacio_ocupado = Espacio.query.filter_by(vehiculo_id=vehiculo.id, estado=True).first()
    if espacio_ocupado:
        return {"message": f"El vehículo {placa} ya está en el espacio {espacio_ocupado.id}"}, 400

    # Buscar espacio libre del mismo tipo
    espacio = Espacio.query.filter_by(tipo_vehiculo_id=vehiculo.tipo_vehiculo_id, estado=False).first()
    if not espacio:
        return {"message": "No hay espacios disponibles para este tipo de vehículo"}, 400

    # Asignar espacio
    espacio.estado = True
    espacio.vehiculo_id = vehiculo.id
    db.session.commit()
    
    # Crear registro de ingreso
    hora_asignacion = datetime.now()
    nuevo_registro = Registro(
        vehiculo_id=vehiculo.id,
        espacio_id=espacio.id,
        hora_ingreso=hora_asignacion
    )
    db.session.add(nuevo_registro)
    db.session.commit()

    return {
        "message": f"Espacio {espacio.id} asignado al vehículo {placa}",
        "hora_asignacion": hora_asignacion.strftime("%Y-%m-%d %H:%M:%S")
    }, 200


# Nuevo GET para mostrar el estado completo del parqueadero
@app.route('/parqueadero/estado', methods=['GET'])
def estado_parqueadero():
    try:
        espacios = Espacio.query.order_by(Espacio.id).all()
        estado = {}

        for e in espacios:
            if e.vehiculo_id:
                v = Vehiculo.query.get(e.vehiculo_id)
                estado[e.id] = v.placa
            else:
                estado[e.id] = None

        return jsonify({
            "estado_parqueadero": estado
        }), 200

    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500

# Registro salida con control de saldo
@app.route('/parqueadero/movimiento', methods=['POST'])
def movimiento():
    try:
        data = request.get_json()
        placa = data.get("placa")
        if not placa:
            return {"message": "Debe enviar la placa"}, 400

        return registrar_salida(placa)

    except VehiculoNoRegistradoError as e:
        return {"error": str(e)}, 404
    except Exception as e:
        return {"error": f"Error inesperado: {str(e)}"}, 500


def registrar_salida(placa):
    # Buscar vehículo
    vehiculo = Vehiculo.query.filter_by(placa=placa).first()
    if not vehiculo:
        raise VehiculoNoRegistradoError(f"El vehículo con placa {placa} no está registrado.")

    # Buscar registro de ingreso activo (sin salida)
    registro_activo = Registro.query.filter_by(vehiculo_id=vehiculo.id, hora_salida=None).first()
    if not registro_activo:
        return {"message": f"El vehículo {placa} no tiene un ingreso activo"}, 400

    # Calcular tiempo
    hora_salida = datetime.now()
    delta = hora_salida - registro_activo.hora_ingreso
    minutos = round(delta.total_seconds() / 60, 2)  # tiempo en minutos

    # Calcular el total a pagar con la tabla tarifas
    total_pago = calcular_tarifa(vehiculo.id, minutos)

    # Verificar saldo del usuario
    usuario = vehiculo.usuario
    saldo_anterior = usuario.saldo

    if saldo_anterior < total_pago:
        return {
            "message": "Saldo insuficiente, debe recargar",
            "saldo_actual": saldo_anterior,
            "total_a_pagar": total_pago,
            "faltante": round(total_pago - saldo_anterior, 2)
        }, 400

    # Registrar salida
    registro_activo.hora_salida = hora_salida
    registro_activo.tiempo_duracion = minutos
    registro_activo.total_pago = total_pago

    # Descontar saldo
    usuario.saldo -= total_pago
    saldo_final = usuario.saldo

    # Liberar espacio
    espacio = Espacio.query.get(registro_activo.espacio_id)
    espacio.estado = False
    espacio.vehiculo_id = None

    db.session.commit()

    return {
        "message": f"Vehículo {placa} salió.",
        "hora_ingreso": registro_activo.hora_ingreso.strftime("%Y-%m-%d %H:%M:%S"),
        "hora_salida": registro_activo.hora_salida.strftime("%Y-%m-%d %H:%M:%S"),
        "tiempo_total_minutos": minutos,
        "total_a_pagar": total_pago,
        "saldo_anterior": saldo_anterior,
        "saldo_final": saldo_final
    }, 200
# Consultar todos los usuarios
@app.route('/usuarios', methods=['GET'])
def obtener_usuarios():
    try:
        usuarios = Usuario.query.all()
        usuarios_list = []
        for usuario in usuarios:
            usuarios_list.append({
                "id": usuario.id,
                "nombre": usuario.nombre,
                "tipo_documento": usuario.tipo_documento.nombre,
                "numero_identificacion": usuario.numero_identificacion,
                "saldo": usuario.saldo
            })
        return jsonify(usuarios_list), 200
    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500


# Consultar todos los vehículos
@app.route('/vehiculos', methods=['GET'])
def obtener_vehiculos():
    try:
        vehiculos = Vehiculo.query.all()
        vehiculos_list = []
        for vehiculo in vehiculos:
            vehiculos_list.append({
                "id": vehiculo.id,
                "placa": vehiculo.placa,
                "tipo_vehiculo": vehiculo.tipo_vehiculo_ref.nombre,
                "propietario": vehiculo.usuario.nombre
            })
        return jsonify(vehiculos_list), 200
    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500
    
    # Endpoint para detalle de usuario y sus vehículos
@app.route('/usuario/<int:usuario_id>/detalle', methods=['GET'])
def obtener_detalle_usuario(usuario_id):
    usuario = Usuario.query.get(usuario_id)
    if not usuario:
        return jsonify({"message": "Usuario no encontrado"}), 404

    vehiculos_info = []
    for vehiculo in usuario.vehiculos:
        vehiculos_info.append({
            "placa": vehiculo.placa,
            "tipo_vehiculo": vehiculo.tipo_vehiculo_ref.nombre
        })

    resultado = {
        "usuario_id": usuario.id,
        "nombre": usuario.nombre,
        "tipo_documento": usuario.tipo_documento.nombre,
        "numero_identificacion": usuario.numero_identificacion,
        "saldo": usuario.saldo,
        "vehiculos": vehiculos_info
    }
    return jsonify(resultado), 200
#Consultar tarifas
@app.route('/tarifas', methods=['GET'])
def obtener_tarifas():
    try:
        tarifas = Tarifa.query.all()
        tarifas_list = []
        for tarifa in tarifas:
            tipo = TipoVehiculo.query.get(tarifa.tipo_vehiculo_id)
            tarifas_list.append({
                "id": tarifa.id,
                "tipo_vehiculo": tipo.nombre if tipo else None,
                "tarifa_hora": tarifa.tarifa_hora
            })
        return jsonify(tarifas_list), 200
    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500

#Calcular tarifa
def calcular_tarifa(vehiculo_id, minutos):
    vehiculo = Vehiculo.query.get(vehiculo_id)
    if not vehiculo:
        return 0

    tarifa = Tarifa.query.filter_by(tipo_vehiculo_id=vehiculo.tipo_vehiculo_id).first()
    if not tarifa:
        return 0

    tarifa_por_minuto = tarifa.tarifa_hora # tarifa_hora se interpreta como costo por minuto 
    total = round(tarifa_por_minuto * minutos, 2)
    return total
#generar reporte de pagos
@app.route('/reportes/pagos', methods=['GET'])
def reporte_pagos():
    try:
        fecha_inicio = request.args.get('fecha_inicio')
        fecha_fin = request.args.get('fecha_fin')
        tipo_vehiculo_id = request.args.get('tipo_vehiculo_id')

        query = Registro.query.filter(Registro.hora_salida.isnot(None))

        if fecha_inicio:
            query = query.filter(Registro.hora_ingreso >= datetime.strptime(fecha_inicio, '%Y-%m-%d'))
        if fecha_fin:
            query = query.filter(Registro.hora_ingreso <= datetime.strptime(fecha_fin, '%Y-%m-%d'))

        if tipo_vehiculo_id:
            query = query.join(Vehiculo).filter(Vehiculo.tipo_vehiculo_id == int(tipo_vehiculo_id))

        registros = query.order_by(Registro.hora_ingreso.desc()).all()

        reporte = []
        total_ingresos = 0.0
        for reg in registros:
            total_pagado = reg.total_pago or 0.0
            total_ingresos += total_pagado
            reporte.append({
                "placa": reg.vehiculo.placa,
                "tipo_vehiculo": reg.vehiculo.tipo_vehiculo_ref.nombre,
                "tiempo_minutos": reg.tiempo_duracion,
                "total_pagado": total_pagado,
                "hora_ingreso": reg.hora_ingreso.strftime("%Y-%m-%d %H:%M"),
                "hora_salida": reg.hora_salida.strftime("%Y-%m-%d %H:%M"),
                "propietario": reg.vehiculo.usuario.nombre
            })

        return jsonify({
            "registros": reporte,
            "total_registros": len(reporte),
            "total_ingresos": round(total_ingresos, 2)
        }), 200

    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500


# Recargar saldo
@app.route('/usuarios/<int:usuario_id>/recargar', methods=['POST'])
def recargar_saldo(usuario_id):
    try:
        data = request.get_json()
        monto = data.get("monto")
        referencia = data.get("referencia")  # opcional

        if monto is None or monto <= 0:
            return jsonify({"message": "Debe enviar un monto válido mayor que cero"}), 400

        usuario = Usuario.query.get(usuario_id)
        if not usuario:
            return jsonify({"message": "Usuario no encontrado"}), 404

        # Guardar saldo anterior
        saldo_anterior = usuario.saldo if usuario.saldo else 0

        # Actualizar saldo
        usuario.saldo = saldo_anterior + monto

        # Registrar recarga
        nueva_recarga = Recarga(
            usuario_id=usuario.id,
            saldo_anterior=saldo_anterior,
            monto_recargado=monto,
            saldo_final=usuario.saldo,
            referencia=referencia
        )

        db.session.add(nueva_recarga)
        db.session.commit()

        return jsonify({
            "message": "Saldo recargado exitosamente",
            "usuario_id": usuario.id,
            "saldo_anterior": saldo_anterior,
            "monto_recargado": monto,
            "saldo_final": usuario.saldo,
            "fecha_recarga": nueva_recarga.fecha_recarga.strftime("%Y-%m-%d %H:%M:%S")
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500
#Generar reporte recarga
@app.route('/usuarios/<int:usuario_id>/recargas', methods=['GET'])
def historial_recargas(usuario_id):
    try:
        usuario = Usuario.query.get(usuario_id)
        if not usuario:
            return jsonify({"message": "Usuario no encontrado"}), 404

        recargas = Recarga.query.filter_by(usuario_id=usuario.id).order_by(Recarga.fecha_recarga.desc()).all()

        historial = []
        for r in recargas:
            historial.append({
                "id": r.id,
                "saldo_anterior": r.saldo_anterior,
                "monto_recargado": r.monto_recargado,
                "saldo_final": r.saldo_final,
                "referencia": r.referencia,
                "fecha_recarga": r.fecha_recarga.strftime("%Y-%m-%d %H:%M:%S")
            })

        return jsonify({
            "usuario_id": usuario.id,
            "nombre": usuario.nombre,
            "recargas": historial
        }), 200

    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500

# --------------------------
# MAIN
# --------------------------
if __name__ == '__main__':
    app.run(debug=True)
