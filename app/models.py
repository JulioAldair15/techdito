from app import db
from datetime import datetime
import unicodedata


_PARTICULAS_APELLIDO = frozenset({
    'DE', 'DEL', 'LA', 'LAS', 'LOS', 'SAN', 'SANTA', 'VDA', 'VDA.', 'VIUDA',
    'MC', 'MAC', 'VAN', 'VON', 'DA', 'DI', 'DO', 'DOS', 'Y', 'E',
})

_PARTICULAS_CASADA = frozenset({'DE', 'VDA', 'VDA.', 'VIUDA'})

_NOMBRES_PILA_COMUNES = frozenset({
    'JUAN', 'JOSE', 'LUIS', 'CARLOS', 'JULIO', 'JORGE', 'VICTOR', 'ROBERTO',
    'CESAR', 'JESUS', 'ALDAIR', 'KEVIN', 'BRAYAN', 'BRYAN', 'DIEGO', 'RENZO',
    'EDGAR', 'OSCAR', 'CRISTIAN', 'CHRISTIAN', 'MARIA', 'ROSA', 'ANA', 'CARMEN',
    'LUZ', 'FLOR', 'RUTH', 'DIANA', 'CLAUDIA', 'MILAGROS', 'LEYSER', 'OSMAN',
    'EDINSON', 'YERSON', 'JEFERSON', 'JEFFERSON', 'ERIKA', 'EVA', 'MARIBEL',
    'JAIME', 'RAUL', 'JERRY', 'DANTE', 'ADRIANA', 'ISABEL', 'LILY', 'JANINA',
    'ELENA', 'PATRICIA', 'SANDRA', 'MONICA', 'VERONICA', 'KAREN', 'KATHERINE',
    'FIORELLA', 'STEPHANIE', 'ESTEFANY', 'JESSICA', 'YESENIA', 'YESSENIA',
    'PAOLA', 'KARLA', 'CARLA', 'SOFIA', 'LUCIA', 'VALERIA', 'ANDREA', 'NATALIA',
    'VANESSA', 'CYNTHIA', 'CINTHIA', 'MELISSA', 'BRENDA', 'LESLIE', 'MAYRA',
    'SILVIA', 'SONIA', 'GLADYS', 'ELIZABETH', 'NANCY', 'NORMA', 'OLGA',
    'SUSANA', 'TERESA', 'BEATRIZ', 'CECILIA', 'ROCIO', 'MARTHA', 'MARTA',
    'ESTHER', 'YOLANDA', 'MIRIAM', 'MYRIAM', 'LILIANA', 'LOURDES', 'MERCEDES',
    'JENNY', 'JHON', 'JOHN', 'JHONATAN', 'JONATHAN', 'JHONNY', 'JOHNNY',
    'ALEX', 'ALEXANDER', 'ALEXIS', 'ANTHONY', 'ANTONY', 'BRUNO', 'DANIEL',
    'DAVID', 'DENNIS', 'EDUARDO', 'EDWIN', 'ELMER', 'ENRIQUE', 'ERICK', 'ERIC',
    'ERNESTO', 'FABIAN', 'FELIPE', 'FELIX', 'FRANK', 'FREDDY', 'GABRIEL',
    'GONZALO', 'GUSTAVO', 'HECTOR', 'HENRY', 'HERNAN', 'HUGO', 'IVAN', 'JAVIER',
    'JEAN', 'JOEL', 'JORDAN', 'JOSUE', 'JUNIOR', 'KENNETH', 'LEONARDO', 'MARCO',
    'MARIO', 'MAURICIO', 'MAX', 'MILTON', 'MOISES', 'NELSON', 'OMAR', 'ORLANDO',
    'PAUL', 'PERCY', 'PIERO', 'RAFAEL', 'RICARDO', 'RICHARD', 'RODRIGO', 'ROGER',
    'ROLANDO', 'RONALD', 'RUBEN', 'SAMUEL', 'SERGIO', 'ULISES', 'WALTER',
    'WILFREDO', 'WILLIAM', 'WILMER', 'WILSON', 'YAIR', 'ZULEMA', 'NAZIA',
    'AMEHINO', 'LUCIO', 'BERNARDO', 'HIPOLITO', 'GIANCARLO', 'GIANFRANCO',
    'PIERINA', 'ANGIE', 'ANALI', 'ANALY', 'KELLY', 'KELY', 'DEYSI', 'DAISY',
    'NOEMI', 'JUDITH', 'ESTEFANIA', 'ABIGAIL', 'CAMILA', 'ALESSANDRA',
})


def _norm_token(tok):
    t = unicodedata.normalize('NFKD', str(tok or '').strip().upper())
    return ''.join(c for c in t if not unicodedata.combining(c))


def separar_apellidos_nombres_peru(texto):
    """
    Divide un nombre completo peruano en (apellidos, nombres, revisar, motivo).
    Maneja partículas compuestas (DE, DEL, LA, LAS, LOS, SAN, SANTA, VDA.) y
    detecta filas guardadas al revés como 'NOMBRES APELLIDOS'.
    """
    limpio = ' '.join(str(texto or '').strip().split())
    if not limpio:
        return '', '', True, 'Texto vacío'

    # Si viene con coma explícita: "APELLIDOS, NOMBRES"
    if ',' in limpio:
        p1, p2 = [p.strip() for p in limpio.split(',', 1)]
        if p1 and p2:
            return p1, p2, False, ''

    tokens = limpio.split(' ')
    norm = [_norm_token(t) for t in tokens]
    n = len(tokens)

    if n == 1:
        return '', tokens[0], True, 'Solo 1 palabra'
    if n == 2:
        # Si la primera palabra parece nombre de pila, marcar para revisión
        if norm[0] in _NOMBRES_PILA_COMUNES and norm[1] not in _NOMBRES_PILA_COMUNES:
            return tokens[1], tokens[0], True, 'Solo 2 palabras (posible orden invertido)'
        return tokens[0], tokens[1], True, 'Solo 2 palabras'

    # Detectar orden invertido: empieza por nombre común y NO termina en nombre común
    primero_es_nombre = norm[0] in _NOMBRES_PILA_COMUNES
    ultimo_es_nombre = norm[-1] in _NOMBRES_PILA_COMUNES
    if primero_es_nombre and not ultimo_es_nombre:
        # Extraer los 2 apellidos desde el final respetando partículas precedentes
        idx = n - 1
        apellidos_rev = []
        for _ in range(2):
            if idx < 0:
                break
            bloque = [tokens[idx]]
            idx -= 1
            while idx >= 0 and norm[idx] in _PARTICULAS_APELLIDO:
                bloque.insert(0, tokens[idx])
                idx -= 1
            apellidos_rev.insert(0, ' '.join(bloque))
        nombres_izq = tokens[:idx + 1]
        if nombres_izq:
            return ' '.join(apellidos_rev), ' '.join(nombres_izq), True, 'Posible orden invertido (Nombres Apellidos)'

    # Orden estándar peruano: APELLIDOS NOMBRES
    i = 0
    tuvo_particula = False

    def _consumir_un_apellido(pos):
        nonlocal tuvo_particula
        start = pos
        while pos < n and norm[pos] in _PARTICULAS_APELLIDO:
            tuvo_particula = True
            pos += 1
        if pos < n:
            pos += 1
        return pos

    # Apellido paterno
    i = _consumir_un_apellido(i)
    # Apellido materno (si queda suficiente texto para al menos 1 nombre)
    if i < n - 1:
        i = _consumir_un_apellido(i)
        # Apellido de casada opcional: "... DE <APELLIDO_ESPOSO> <NOMBRES>"
        if i < n - 2 and norm[i] in _PARTICULAS_CASADA:
            pos_casada = _consumir_un_apellido(i)
            if pos_casada < n:
                tuvo_particula = True
                i = pos_casada

    ap_tokens = tokens[:i]
    nm_tokens = tokens[i:]

    if not nm_tokens:
        # Fallback seguro: dejar al menos la última palabra como nombre
        ap_tokens = tokens[:-1]
        nm_tokens = tokens[-1:]
        return ' '.join(ap_tokens), ' '.join(nm_tokens), True, 'Apellido compuesto largo (verificar)'

    motivos = []
    if tuvo_particula:
        motivos.append('Apellido compuesto con partícula')
    if len(nm_tokens) >= 3:
        motivos.append('3 o más palabras en nombres')
    if any(t in _PARTICULAS_APELLIDO for t in norm[i:]):
        motivos.append('Partícula en nombres (posible apellido compuesto)')

    return ' '.join(ap_tokens), ' '.join(nm_tokens), bool(motivos), '; '.join(motivos)


def expr_nombre_empleado(model=None):
    """Expresión SQL (MySQL) equivalente a Empleado.nombre_completo ('APELLIDOS NOMBRES')."""
    from sqlalchemy import case, func
    cls = model or Empleado
    ap = func.trim(func.coalesce(cls.apellidos, ''))
    nm = func.trim(func.coalesce(cls.nombres, ''))
    return case(
        (ap != '', func.trim(func.concat(ap, ' ', nm))),
        else_=nm,
    )


class Empleado(db.Model):
    __tablename__ = 'empleado'
    id_empleado = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    apellidos = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    cod_ope = db.Column(db.String(250), nullable=True)

    @property
    def nombre_completo(self):
        """Devuelve siempre 'APELLIDOS NOMBRES' si apellidos está poblado; si no (legado), devuelve nombres."""
        ap = (self.apellidos or '').strip()
        nm = (self.nombres or '').strip()
        if ap and nm:
            return f"{ap} {nm}"
        return ap or nm

    @classmethod
    def expr_nombre_completo(cls):
        return expr_nombre_empleado(cls)

    fecha_nacimiento = db.Column(db.Date)
    sexo = db.Column(db.String(50))
    estado_civil = db.Column(db.String(20))
    direccion = db.Column(db.String(255))
    telefono = db.Column(db.String(20))
    correo = db.Column(db.String(100))

    tipo_contrato = db.Column(db.String(50))
    jornada_laboral = db.Column(db.String(50))
    regimen_laboral = db.Column(db.String(50))
    estado = db.Column(db.String(20), default='ACTIVO')

    fecha_ingreso = db.Column(db.Date)
    fecha_cese = db.Column(db.Date)

    hora_ingreso = db.Column(db.String(10), nullable=True)
    hora_salida = db.Column(db.String(10), nullable=True)
    refrigerio_inicio = db.Column(db.String(10), nullable=True)
    refrigerio_fin = db.Column(db.String(10), nullable=True)

    usuarios = db.relationship('Usuario', backref='empleado', lazy=True)
    lecturas = db.relationship('EmpleadoLectura', backref='empleado', lazy=True)
    distribuciones = db.relationship('EmpleadoDistribucion', backref='empleado', lazy=True)
    inspecciones = db.relationship('EmpleadoInspecciones', backref='empleado', lazy=True)
    catastros = db.relationship('EmpleadoCatastro', backref='empleado', lazy=True)
    persuasivas = db.relationship('EmpleadoPersuasivas', backref='empleado', lazy=True)
    medidores = db.relationship('EmpleadoMedidores', backref='empleado', lazy=True)
    recaudaciones = db.relationship('EmpleadoRecaudacion', backref='empleado', lazy=True)
    administrativos = db.relationship('EmpleadoAdministrativo', backref='empleado', lazy=True)

    remuneraciones = db.relationship('Remuneracion', backref='empleado', lazy=True)
    descuentos = db.relationship('Descuento', backref='empleado', lazy=True)
    cuentas_bancarias = db.relationship('DatosBancarios', backref='empleado', lazy=True)
    beneficios = db.relationship('BeneficioSocial', backref='empleado', lazy=True)
    documentos = db.relationship('DocumentoEmpleado', backref='empleado', lazy=True)
    cargas = db.relationship('CargaFamiliar', backref='empleado', lazy=True)

class Usuario(db.Model):
    __tablename__ = 'usuario'
    id_usuario = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.String(255), nullable=True)
    contraseña = db.Column(db.String(255), nullable=True)
    tipousu = db.Column(db.String(255), nullable=True)
    rol = db.Column(db.String(255), nullable=False)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)


class AuditoriaAcceso(db.Model):
    __tablename__ = 'auditoria_acceso'
    id = db.Column(db.Integer, primary_key=True)
    id_usuario_a = db.Column(db.Integer, nullable=False)
    usuario = db.Column(db.String(50), nullable=False)
    evento = db.Column(db.String(50), nullable=False)  
    modulo = db.Column(db.String(100), nullable=True)  
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    duracion_sesion = db.Column(db.Integer)

class EmpleadoLectura(db.Model):
    __tablename__ = 'empleado_lectura'
    id_lectura = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoDistribucion(db.Model):
    __tablename__ = 'empleado_distribucion'
    id_distribucion = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoInspecciones(db.Model):
    __tablename__ = 'empleado_inspecciones'
    id_inspecciones = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoCatastro(db.Model):
    __tablename__ = 'empleado_catastro'
    id_catastro = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoPersuasivas(db.Model):
    __tablename__ = 'empleado_persuasivas'
    id_persuasivas = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoMedidores(db.Model):
    __tablename__ = 'empleado_medidores'
    id_medidores = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoNorte(db.Model):
    __tablename__ = 'empleado_norte'
    id_norte = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoRecaudacion(db.Model):
    __tablename__ = 'empleado_recaudacion'
    id_recaudacion = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.String(10), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class EmpleadoAdministrativo(db.Model):
    __tablename__ = 'empleado_administrativo'
    id_administrativo = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250), nullable=True)
    dni = db.Column(db.String(250), nullable=True)
    cargo = db.Column(db.String(250), nullable=True)
    area = db.Column(db.String(250), nullable=True)
    mes = db.Column(db.String(250), nullable=True)
    fec_asist = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(250), nullable=True)
    justificacion = db.Column(db.String(250), nullable=True)
    pasajes = db.Column(db.Numeric(10, 2), nullable=True)
    ruta = db.Column(db.String(255), nullable=True)
    viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    cod_ope = db.Column(db.String(255), nullable=True)
    hora_ingreso = db.Column(db.Time, nullable=True)
    hora_salida = db.Column(db.Time, nullable=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)

class ReporteLectura(db.Model):
    __tablename__ = 'reporte_lectura'

    id_reportelectura = db.Column(db.Integer, primary_key=True)
    CLICODFAC = db.Column(db.String(255), nullable=True)
    NOMBRE = db.Column(db.String(255), nullable=True)
    URBANIZAC = db.Column(db.String(255), nullable=True)
    CALLE = db.Column(db.String(255), nullable=True)
    CLIMUNRO = db.Column(db.String(255), nullable=True)
    MEDCODYGO = db.Column(db.String(255), nullable=True)
    LECTURA = db.Column(db.String(255), nullable=True)
    FECLEC = db.Column(db.String(255), nullable=True)
    OBS1 = db.Column(db.String(255), nullable=True)
    OBS2 = db.Column(db.String(255), nullable=True)
    REFUBIME = db.Column(db.String(255), nullable=True)
    NEWMED = db.Column(db.String(255), nullable=True)
    CICLO = db.Column(db.String(255), nullable=True)
    CARGA = db.Column(db.String(255), nullable=True)
    ORDENRUTA = db.Column(db.String(255), nullable=True)
    TIPOLECTURA = db.Column(db.String(255), nullable=True)
    NOMBREOPERADOR = db.Column(db.String(255), nullable=True)
    PROMEDIOSEDALIB = db.Column(db.String(255), nullable=True)


class Material(db.Model):
    __tablename__ = 'materiales'
    id_material = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(255), unique=True, nullable=False)
    asignaciones = db.relationship('MaterialAsignado', backref='material_rel', lazy=True)


class CargaDia(db.Model):
    __tablename__ = 'carga_dia'
    id_carga = db.Column(db.Integer, primary_key=True)
    suministro = db.Column(db.String(255), nullable=True)
    direccion = db.Column(db.String(255), nullable=True)
    actividad = db.Column(db.String(100), nullable=True)
    fecha_ejecutar = db.Column(db.Date, nullable=True)
    operario = db.Column(db.String(255), nullable=True) 
    materiales_asignados = db.relationship('MaterialAsignado', backref='carga_rel', lazy=True)


class MaterialAsignado(db.Model):
    __tablename__ = 'material_asignado'
    id_asignado = db.Column(db.Integer, primary_key=True)
    cantidad = db.Column(db.Numeric(10, 2), nullable=True)

    id_carga = db.Column(db.Integer, db.ForeignKey('carga_dia.id_carga'), nullable=False)
    id_material = db.Column(db.Integer, db.ForeignKey('materiales.id_material'), nullable=False)
    cargas_ejecutadas = db.relationship('CargaEjecutada', backref='asignacion_rel', lazy=True)


class CargaEjecutada(db.Model):
    __tablename__ = 'carga_ejecutada'
    id_ejecucion = db.Column(db.Integer, primary_key=True)
    fecha_ejecucion = db.Column(db.Date, nullable=True)
    cantidad_u = db.Column(db.Numeric(10, 2), nullable=True)
    material_u = db.Column(db.String(255), nullable=True) 
    
    id_asignado = db.Column(db.Integer, db.ForeignKey('material_asignado.id_asignado'), nullable=False)
    devolucion = db.relationship('MaterialDevuelto', backref='ejecucion_rel', uselist=False, lazy=True)
    

class MaterialDevuelto(db.Model):
    __tablename__ = 'material_devuelto'
    id_devuelto = db.Column(db.Integer, primary_key=True)
    devuelto = db.Column(db.Numeric(10, 2), nullable=True)
    pendiente_dev = db.Column(db.Numeric(10, 2), nullable=True)

    id_ejecucion = db.Column(db.Integer, db.ForeignKey('carga_ejecutada.id_ejecucion'), nullable=False)


class DataCatastroV2(db.Model):
    __tablename__ = 'data_catastro'

    id_data = db.Column(db.Integer, primary_key=True, autoincrement=True)
    agrupado = db.Column(db.String(255), nullable=True)
    codigo_cliente = db.Column(db.String(255), nullable=True)
    cod_cat_nuevo_cliente = db.Column(db.String(255), nullable=True)
    suministro_p = db.Column(db.String(255), nullable=True)
    nombre = db.Column(db.String(255), nullable=True)
    sector = db.Column(db.String(100), nullable=True)
    manzana = db.Column(db.String(100), nullable=True)
    lote = db.Column(db.String(100), nullable=True)
    ciclo = db.Column(db.String(50), nullable=True)
    este = db.Column(db.Numeric(10, 2), nullable=True)
    norte = db.Column(db.Numeric(10, 2), nullable=True)
    codigo_inspeccion_perdidas = db.Column(db.String(255), nullable=True)
    fecha_empadronamiento = db.Column(db.Date, nullable=True)


class RegistroTrabajo(db.Model):
    __tablename__ = 'registro_trabajo'

    id_registro = db.Column(db.String(50), primary_key=True) 
    codigo_inspeccion_perdidas = db.Column(db.String(50), nullable=True)
    suministro = db.Column(db.String(50), nullable=True)
    nombre = db.Column(db.String(255), nullable=True)
    ciclo = db.Column(db.String(20), nullable=True)
    localidad = db.Column(db.String(100), nullable=True)
    urba = db.Column(db.String(100), nullable=True)
    calle2 = db.Column(db.String(255), nullable=True)
    nromuni = db.Column(db.String(50), nullable=True)
    numero_documento = db.Column(db.String(20), nullable=True)
    latitud = db.Column(db.Numeric(11, 8), nullable=True)
    longitud = db.Column(db.Numeric(11, 8), nullable=True)
    este = db.Column(db.String(50), nullable=True) 
    norte = db.Column(db.String(50), nullable=True) 
    fecha_cargue = db.Column(db.Date, nullable=True)
    operario = db.Column(db.String(100), nullable=True)
    fecha_ini_ejecucion = db.Column(db.Date, nullable=True)
    hora_ini_ejecucion = db.Column(db.Time, nullable=True) 
    fecha_fin_ejecucion = db.Column(db.Date, nullable=True)
    hora_fin_ejecucion = db.Column(db.Time, nullable=True) 
    estado = db.Column(db.String(50), nullable=True)
    actividad = db.Column(db.String(100), nullable=True)


class Imagen(db.Model):
    __tablename__ = 'imagenes'

    id = db.Column(db.BigInteger, primary_key=True)
    carpeta = db.Column(db.String(255), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    path = db.Column(db.Text)
    leyenda = db.Column(db.String(100))
    origen = db.Column(db.String(50), nullable=False)
    suministro = db.Column(db.String(15))

    created_at = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp(),
                        onupdate=db.func.current_timestamp())

# =========================
# 💰 REMUNERACIONES
# =========================
class Remuneracion(db.Model):
    __tablename__ = 'remuneraciones'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)

    sueldo_basico = db.Column(db.Numeric(10, 2), nullable=False)
    asignacion_familiar = db.Column(db.Numeric(10, 2), default=0)
    bonificacion = db.Column(db.Numeric(10, 2), default=0)
    comisiones = db.Column(db.Numeric(10, 2), default=0)
    horas_extras = db.Column(db.Numeric(10, 2), default=0)

    moneda = db.Column(db.String(10), default='PEN')
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)


# =========================
# 🏛️ PERFIL DE PLANILLA / PENSIÓN (AFP / ONP / RENTA 5TA)
# =========================
class EmpleadoPlanillaPerfil(db.Model):
    __tablename__ = 'empleado_planilla_perfil'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, unique=True, nullable=False, index=True)

    # ONP | AFP_INTEGRA | AFP_PRIMA | AFP_PROFUTURO | AFP_HABITAT | SIN_REGIMEN
    regimen_pension = db.Column(db.String(30), nullable=False, default='ONP')
    # MIXTA (sobre saldo -> comisión flujo 0%) | FLUJO (sobre remuneración)
    tipo_comision = db.Column(db.String(15), nullable=False, default='MIXTA')
    cuspp = db.Column(db.String(25), nullable=True)
    exonerado_seguro_afp = db.Column(db.Boolean, nullable=False, default=False)
    tiene_asignacion_familiar = db.Column(db.Boolean, nullable=False, default=False)
    aplica_renta_5ta = db.Column(db.Boolean, nullable=False, default=True)
    # AUTO (Administrativo o con marcación -> OFICINA; resto -> CAMPO) | OFICINA | CAMPO
    modalidad_asistencia = db.Column(db.String(15), nullable=False, default='AUTO')
    eps_mensual = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    retencion_judicial_pct = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    retencion_judicial_fija = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    observacion = db.Column(db.String(255), nullable=True)
    actualizado_en = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# =========================
# 🧮 DESCUENTOS
# =========================
class Descuento(db.Model):
    __tablename__ = 'descuentos'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)

    tipo_descuento = db.Column(db.String(50))
    monto = db.Column(db.Numeric(10, 2))
    descripcion = db.Column(db.String(255))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)


# =========================
# 🏦 DATOS BANCARIOS
# =========================
class DatosBancarios(db.Model):
    __tablename__ = 'datos_bancarios'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)

    banco = db.Column(db.String(100))
    tipo_cuenta = db.Column(db.String(50))
    numero_cuenta = db.Column(db.String(50))
    cci = db.Column(db.String(50))


# =========================
# 📅 BENEFICIOS SOCIALES
# =========================
class BeneficioSocial(db.Model):
    __tablename__ = 'beneficios_sociales'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)

    cts = db.Column(db.Numeric(10, 2), default=0)
    gratificacion = db.Column(db.Numeric(10, 2), default=0)
    vacaciones_truncas = db.Column(db.Numeric(10, 2), default=0)
    liquidacion = db.Column(db.Numeric(10, 2), default=0)

    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)


# =========================
# 📂 TIPOS DE DOCUMENTO
# =========================
class TipoDocumento(db.Model):
    __tablename__ = 'tipos_documento'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)


# =========================
# 📂 DOCUMENTOS EMPLEADO
# =========================
class DocumentoEmpleado(db.Model):
    __tablename__ = 'documentos_empleado'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)
    tipo_documento_id = db.Column(db.Integer, db.ForeignKey('tipos_documento.id'), nullable=False)

    nombre_archivo = db.Column(db.String(255))
    ruta_archivo = db.Column(db.String(255))
    fecha_emision = db.Column(db.Date)
    fecha_vencimiento = db.Column(db.Date)
    observaciones = db.Column(db.Text)

    fecha_subida = db.Column(db.DateTime, default=datetime.utcnow)


# =========================
# 👨‍👩‍👧‍👦 CARGAS FAMILIARES
# =========================
class CargaFamiliar(db.Model):
    __tablename__ = 'cargas_familiares'

    id = db.Column(db.Integer, primary_key=True)
    empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)

    nombres = db.Column(db.String(150), nullable=False)
    parentesco = db.Column(db.String(50))
    fecha_nacimiento = db.Column(db.Date)
    dni = db.Column(db.String(20))

    es_dependiente = db.Column(db.Boolean, default=True)
    aplica_asignacion = db.Column(db.Boolean, default=True)

    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    documentos = db.relationship('DocumentoCarga', backref='carga', lazy=True)


# =========================
# 📎 DOCUMENTOS CARGAS
# =========================
class DocumentoCarga(db.Model):
    __tablename__ = 'documentos_cargas'

    id = db.Column(db.Integer, primary_key=True)
    carga_id = db.Column(db.Integer, db.ForeignKey('cargas_familiares.id'), nullable=False)
    tipo_documento_id = db.Column(db.Integer, db.ForeignKey('tipos_documento.id'), nullable=False)

    ruta_archivo = db.Column(db.String(255))
    fecha_subida = db.Column(db.DateTime, default=datetime.utcnow)

# =========================
# 📎 DOCUMENTOS EMPLEADO
# =========================
# class DocumentoEmpleado(db.Model):
#     __tablename__ = 'documentos_empleados'

#     id = db.Column(db.Integer, primary_key=True)
#     empleado_id = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)
#     tipo_documento_id = db.Column(db.Integer, db.ForeignKey('tipos_documento.id'), nullable=False)

#     ruta_archivo = db.Column(db.String(255))
#     fecha_subida = db.Column(db.DateTime, default=datetime.utcnow)


# ==========================================
# 📦 MÓDULO DE INVENTARIO Y ALMACÉN
# ==========================================

class Categoria(db.Model):
    __tablename__ = 'categorias'
    id_categoria = db.Column(db.Integer, primary_key=True)
    tipo_categoria = db.Column(db.String(100), nullable=False)
    estado = db.Column(db.String(20), default='ACTIVO')
    codigo_prefijo = db.Column(db.String(10), unique=True, nullable=True)

    # Relación
    productos = db.relationship('Producto', backref='categoria', lazy=True)


class Producto(db.Model):
    __tablename__ = 'productos'
    id_producto = db.Column(db.Integer, primary_key=True)
    id_categoria = db.Column(db.Integer, db.ForeignKey('categorias.id_categoria'), nullable=False)
    
    codigo_identificador = db.Column(db.String(50), unique=True, nullable=False)
    nombre_prod = db.Column(db.String(250), nullable=False)
    unidad_medida = db.Column(db.String(50))
    stock = db.Column(db.Numeric(10, 2), default=0.00)
    precio_igv = db.Column(db.Numeric(10, 2), default=0.00)
    estado = db.Column(db.String(20), default='ACTIVO')

    # Relaciones
    movimientos = db.relationship('MovimientoDetalle', backref='producto_rel', lazy=True)
    auditorias = db.relationship('InventarioAuditoria', backref='producto_auditado', lazy=True)


class Proveedor(db.Model):
    __tablename__ = 'proveedores'
    id_proveedor = db.Column(db.Integer, primary_key=True)
    ruc = db.Column(db.String(15), unique=True, nullable=False)
    razon_social = db.Column(db.String(250), nullable=False)
    nombre_comercial = db.Column(db.String(250))
    celular = db.Column(db.String(20))
    correo = db.Column(db.String(100))
    direccion = db.Column(db.String(255))
    estado = db.Column(db.String(20), default='ACTIVO')

    # Relación
    entradas = db.relationship('Entrada', backref='proveedor', lazy=True)


class Entrada(db.Model):
    __tablename__ = 'entradas'
    id_entrada = db.Column(db.Integer, primary_key=True)
    id_proveedor = db.Column(db.Integer, db.ForeignKey('proveedores.id_proveedor'), nullable=False)
    id_empleado_receptor = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)
    
    fecha_ingreso = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_factura = db.Column(db.Date)
    nro_factura = db.Column(db.String(50))
    nro_guia = db.Column(db.String(50))
    obs_entrada = db.Column(db.Text)
    adjunto_entrada = db.Column(db.String(255)) # Ruta del archivo

    # Relación
    detalles = db.relationship('MovimientoDetalle', backref='entrada_rel', lazy=True, cascade="all, delete-orphan")


class Salida(db.Model):
    __tablename__ = 'salidas'
    id_salida = db.Column(db.Integer, primary_key=True)
    id_empleado_solicitante = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)
    
    fecha_salida = db.Column(db.DateTime, default=datetime.utcnow)
    obs_salida = db.Column(db.Text)
    adjunto_salida = db.Column(db.String(255)) # Ruta del archivo
    empleado = db.relationship('Empleado', backref='solicitudes_salida', foreign_keys=[id_empleado_solicitante])
    # Relación
    detalles = db.relationship('MovimientoDetalle', backref='salida_rel', lazy=True, cascade="all, delete-orphan")


class MovimientoDetalle(db.Model):
    __tablename__ = 'movimientos_detalle'
    id_movimiento = db.Column(db.Integer, primary_key=True)
    id_producto = db.Column(db.Integer, db.ForeignKey('productos.id_producto'), nullable=False)
    id_entrada = db.Column(db.Integer, db.ForeignKey('entradas.id_entrada'), nullable=True)
    id_salida = db.Column(db.Integer, db.ForeignKey('salidas.id_salida'), nullable=True)
    id_lote_origen = db.Column(db.Integer, db.ForeignKey('movimientos_detalle.id_movimiento'), nullable=True)

    observaciones = db.Column(db.Text, nullable=True)
    
    tipo_movimiento = db.Column(db.String(20), nullable=False)
    cantidad = db.Column(db.Numeric(10, 2), nullable=False)

    precio_unitario = db.Column(db.Numeric(10, 2), nullable=True) 
    estado = db.Column(db.String(20), default='ACTIVO')
    stock_restante = db.Column(db.Numeric(10, 2), nullable=True)
    stock_historico = db.Column(db.Numeric(10, 2), nullable=True)
    talla = db.Column(db.String(20), nullable=True)
    id_empleado_recupero = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)


class InventarioAuditoria(db.Model):
    __tablename__ = 'inventario_auditoria'
    id_auditoria = db.Column(db.Integer, primary_key=True)
    id_producto = db.Column(db.Integer, db.ForeignKey('productos.id_producto'), nullable=False)
    id_empleado_auditor = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=False)
    
    fecha_registro_inventario = db.Column(db.DateTime, default=datetime.utcnow)
    stock_sistema = db.Column(db.Numeric(10, 2), nullable=False)
    conteo_fisico = db.Column(db.Numeric(10, 2), nullable=False)
    diferencia = db.Column(db.Numeric(10, 2), nullable=False)
    observaciones = db.Column(db.Text)

class MatrizValidacion(db.Model):
    __tablename__ = 'matriz_validacion'

    id_matriz = db.Column(db.Integer, primary_key=True, autoincrement=True)
    
    # Campos extraídos directamente del CSV
    clicodfac = db.Column(db.String(50), nullable=True)  # Suministro
    medcodygo = db.Column(db.String(50), nullable=True)  # Código de Medidor
    lectura = db.Column(db.String(50), nullable=True)
    feclec = db.Column(db.String(20), nullable=True)
    horalec = db.Column(db.String(20), nullable=True)
    obs1 = db.Column(db.String(100), nullable=True)
    obs2 = db.Column(db.String(100), nullable=True)
    newmed = db.Column(db.String(50), nullable=True)
    operador = db.Column(db.String(150), nullable=True)

    ciclo = db.Column(db.String(50), nullable=True)
    carga = db.Column(db.String(50), nullable=True)
    periodo = db.Column(db.String(50), nullable=True)

    # Campos de gestión interna y validación (Solicitados)
    fecha_subida = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_validacion = db.Column(db.DateTime, nullable=True)
    estado = db.Column(db.String(50), default='PENDIENTE')
    nueva_lect = db.Column(db.String(50), nullable=True)
    nueva_obs = db.Column(db.String(100), nullable=True)
    nuevo_obs2 = db.Column(db.String(100), nullable=True)
    nuevo_med = db.Column(db.String(50), nullable=True)

    urbanizacion = db.Column(db.String(150), nullable=True)
    calle        = db.Column(db.String(200), nullable=True)
    nromuni      = db.Column(db.String(50),  nullable=True)

    latitud  = db.Column(db.Numeric(10, 8), nullable=True)
    longitud = db.Column(db.Numeric(11, 8), nullable=True)
    este     = db.Column(db.Numeric(12, 4), nullable=True)   
    norte    = db.Column(db.Numeric(12, 4), nullable=True)   

    fecha_lectura = db.Column(db.Date, nullable=True, index=True)   # feclec convertido a fecha real
    id_empleado   = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado'), nullable=True)


class OperadorAlias(db.Model):
    """Cómo viene escrito un operario en el CSV de lecturas -> su empleado (lo confirma el supervisor)."""
    __tablename__ = 'operador_alias'
    clave = db.Column(db.String(190), primary_key=True)    # palabras normalizadas y ordenadas
    id_empleado = db.Column(db.Integer, nullable=False, index=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)


class CoordenadaManual(db.Model):
    """Ubicacion de un suministro fijada a mano por el supervisor en el mapa de Rutas.
    Manda sobre catastro en los siguientes ruteos."""
    __tablename__ = 'coordenada_manual'
    suministro = db.Column(db.String(50), primary_key=True)
    lat = db.Column(db.Numeric(11, 8), nullable=False)
    lon = db.Column(db.Numeric(11, 8), nullable=False)
    lat_anterior = db.Column(db.Numeric(11, 8), nullable=True)
    lon_anterior = db.Column(db.Numeric(11, 8), nullable=True)
    origen_anterior = db.Column(db.String(60), nullable=True)
    direccion = db.Column(db.String(300), nullable=True)
    localidad = db.Column(db.String(100), nullable=True)
    id_usuario = db.Column(db.Integer, nullable=True)
    usuario = db.Column(db.String(150), nullable=True)
    fecha = db.Column(db.DateTime, nullable=True)


class CoordenadaGisSedalib(db.Model):
    """Lo que respondio el GIS de Sedalib por suministro (centro del lote, UTM 17S).
    Es una cache: evita volver a consultar a Sedalib en cada ruteo."""
    __tablename__ = 'coordenada_gis_sedalib'
    suministro = db.Column(db.String(50), primary_key=True)
    este = db.Column(db.Numeric(12, 3), nullable=True)
    norte = db.Column(db.Numeric(12, 3), nullable=True)
    encontrado = db.Column(db.Boolean, nullable=False, default=False)
    fecha = db.Column(db.DateTime, nullable=False)


class FotoFecha(db.Model):
    """Fecha de cada foto del historial (Last-Modified del servidor de fotos).
    Es una cache: las fotos no cambian, asi que cada una se consulta una sola vez."""
    __tablename__ = 'foto_fecha'
    clave = db.Column(db.String(40), primary_key=True)     # sha1 de la URL de la foto
    fecha = db.Column(db.DateTime, nullable=True)
    revisado = db.Column(db.DateTime, nullable=False)


class UnidadMedida(db.Model):
    __tablename__ = 'unidad_medida'
    id_unidad = db.Column(db.Integer, primary_key=True)
    nombre_unidad = db.Column(db.String(50), unique=True, nullable=False)




carta_referencia = db.Table('carta_referencia',
    db.Column('carta_origen_id', db.Integer, db.ForeignKey('cartas.id', ondelete='CASCADE'), primary_key=True),
    db.Column('carta_destino_id', db.Integer, db.ForeignKey('cartas.id', ondelete='CASCADE'), primary_key=True)
)

class Carta(db.Model):
    __tablename__ = 'cartas'

    id = db.Column(db.Integer, primary_key=True)
    numero_carta = db.Column(db.String(100), unique=True, nullable=False) # Ej: "Carta N° 045-2026-SEDALIB"
    asunto = db.Column(db.String(255), nullable=False)
    tipo = db.Column(db.Enum('EMITIDA', 'RECIBIDA', name='tipo_carta_enum'), nullable=False)
    
    # CORRECCIÓN 1: Ambos en True para evitar bloqueos en Base de Datos
    fecha_emision = db.Column(db.Date, nullable=True) 
    fecha_recepcion = db.Column(db.Date, nullable=True) 
    
    ruta_pdf = db.Column(db.String(255), nullable=False) # Ubicación del archivo escaneado
    estado = db.Column(db.Enum('PENDIENTE', 'ATENDIDA', 'ARCHIVADA', name='estado_carta_enum'), default='PENDIENTE')
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)

    fecha_limite = db.Column(db.Date, nullable=True)

    # RELACIÓN MUCHOS A MUCHOS (El núcleo de la trazabilidad)
    referencias_pasadas = db.relationship(
        'Carta',
        secondary=carta_referencia,
        primaryjoin=(id == carta_referencia.c.carta_origen_id),
        secondaryjoin=(id == carta_referencia.c.carta_destino_id),
        backref=db.backref('referencias_futuras', lazy='dynamic'), 
        lazy='subquery'
    )

    # CORRECCIÓN 2: Esta función es vital para que Flask pueda enviar los datos a tu HTML
    def to_dict(self):
        return {
            "id": self.id,
            "numero_carta": self.numero_carta,
            "asunto": self.asunto,
            "tipo": self.tipo,
            "fecha": self.fecha_emision.strftime('%d/%m/%Y') if self.tipo == 'EMITIDA' and self.fecha_emision else (self.fecha_recepcion.strftime('%d/%m/%Y') if self.fecha_recepcion else '-'),
            "fecha_limite": self.fecha_limite.strftime('%d/%m/%Y') if self.fecha_limite else '-',
            "estado": self.estado,
            "ruta_pdf": self.ruta_pdf
        }
    


class Produccion(db.Model):
    __tablename__ = 'produccion'
 
    id_produccion = db.Column(db.Integer, primary_key=True)
 
    # Datos de ubicación y suministro
    suministro = db.Column(db.String(20), nullable=False)
    ciclo = db.Column(db.String(10), nullable=True)
    localidad = db.Column(db.String(100), nullable=True)
    urba = db.Column(db.String(100), nullable=True)
    calle = db.Column(db.String(150), nullable=True)
    nromuni = db.Column(db.String(20), nullable=True)
 
    # Manejo híbrido de empleados (Texto crudo del CSV + Relación real)
    operario_csv = db.Column(db.String(150), nullable=False)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado', ondelete='SET NULL'), nullable=True)
 
    # Tiempos de ejecución
    fecha_inicio = db.Column(db.Date, nullable=True)
    hora_ini = db.Column(db.Time, nullable=True)
    fecha_fin = db.Column(db.Date, nullable=True)
    hora_fin = db.Column(db.Time, nullable=True)
 
    # Detalles de la tarea
    actividad = db.Column(db.String(50), nullable=True)
    cod_perd = db.Column(db.String(20), nullable=True)
 
    # Georreferenciación (Numeric es el equivalente a DECIMAL en SQLAlchemy)
    este = db.Column(db.Numeric(12, 4), nullable=True)
    norte = db.Column(db.Numeric(12, 4), nullable=True)
    latitud = db.Column(db.Numeric(10, 8), nullable=True)
    longitud = db.Column(db.Numeric(11, 8), nullable=True)
 
    # ------------------------------------------------------------------
    # DIGITACIÓN
    # ------------------------------------------------------------------
    fecha_ini_dig = db.Column(db.DateTime, nullable=True)   # 👈 era db.Date
    fecha_fin_dig = db.Column(db.DateTime, nullable=True)   # 👈 era db.Date
    analista      = db.Column(db.String(150), nullable=True)
    id_analista   = db.Column(db.Integer, nullable=True)    # 👈 NUEVO
 
    def __repr__(self):
        return f'<Produccion {self.suministro} - {self.actividad}>'

class CargaDiaria(db.Model):
    __tablename__ = 'carga_diaria'
    
    id_carga = db.Column(db.Integer, primary_key=True)
    id_empleado = db.Column(db.Integer, db.ForeignKey('empleado.id_empleado', ondelete='CASCADE'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    
    # 🔥 NUEVO CAMPO: Registra qué área le asignó la carga
    area_asignadora = db.Column(db.String(250), nullable=True) 

    empleado = db.relationship('Empleado', backref=db.backref('cargas_diarias', lazy=True))


class CoordenadasCatastro(db.Model):
    __tablename__ = 'coordenadas_catastro'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    localidad = db.Column(db.String(100))
    urbaniza = db.Column(db.String(100))
    calle = db.Column(db.String(150))
    clicodfac = db.Column(db.String(50), index=True) # Indexado para búsquedas rápidas
    nombre = db.Column(db.String(150))
    nromuni = db.Column(db.String(20))
    medidor = db.Column(db.String(50))
    ciclo = db.Column(db.Integer)
    coord_x = db.Column(db.Numeric(20, 8))
    coord_y = db.Column(db.Numeric(20, 8))


class BitacoraAlmacen(db.Model):
    __tablename__ = 'bitacora_almacen'
 
    id_bitacora    = db.Column(db.Integer, primary_key=True)
    fecha          = db.Column(db.DateTime, nullable=False, index=True)  
    id_usuario     = db.Column(db.Integer, nullable=True, index=True)     
    usuario_login  = db.Column(db.String(255))                            
    usuario_nombre = db.Column(db.String(255))                            
    ip             = db.Column(db.String(45))
 
    accion         = db.Column(db.String(20), nullable=False, index=True) 
    entidad        = db.Column(db.String(30), nullable=False)             
    id_registro    = db.Column(db.String(100))
    descripcion    = db.Column(db.String(500))
    datos_antes    = db.Column(db.Text)                                   
    datos_despues  = db.Column(db.Text)                                   
 
    __table_args__ = (
        db.Index('idx_bit_entidad_reg', 'entidad', 'id_registro'),
    )


class Digitacion(db.Model):

    __tablename__ = 'digitacion'
 
    id_digitacion = db.Column(db.Integer, primary_key=True)
 
    origen      = db.Column(db.String(30), nullable=False, default='CATASTRO')
    analista    = db.Column(db.String(150), nullable=False)
    id_analista = db.Column(db.Integer, nullable=True)
    fecha_dig   = db.Column(db.DateTime, nullable=False)
    suministro  = db.Column(db.String(30), nullable=False, default='')
    cod_catastral = db.Column(db.String(30), nullable=True)
 
    id_produccion = db.Column(db.Integer, nullable=True)
 
    fecha_carga   = db.Column(db.DateTime, nullable=True)
    usuario_carga = db.Column(db.String(100), nullable=True)
 
    def __repr__(self):
        return f'<Digitacion {self.origen} {self.analista} {self.fecha_dig}>'