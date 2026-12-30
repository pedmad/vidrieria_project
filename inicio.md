# 🏭 Vidriería Central - Sistema de Cotización

> **Sistema backend desarrollado en FastAPI** para automatizar el cálculo de insumos, estimar mermas y sobrantes, sumar gastos operativos y exportar cotizaciones formales en formato PDF.

---

## 🛠️ Stack Tecnológico

| Tecnología | Descripción |
|------------|-------------|
| **FastAPI** | Framework web con validaciones Pydantic |
| **PostgreSQL 16** | Base de datos en contenedor Docker |
| **Python 3.12+** | Ejecutado en entorno virtual `.venv` |
| **Docker** | Contenedorización del servicio de BD |

---

## 🐋 Infraestructura Docker

### Base de Datos

```yaml
services:
  db:
    image: postgres:16-alpine
    container_name: vidrieria_db
    environment:
      POSTGRES_USER: admin
      POSTGRES_PASSWORD: Pass123
      POSTGRES_DB: vidrieria_madero_db
    ports:
      - "5432:5432"
```

**Credenciales de conexión:**
- `postgresql://admin:Pass123@localhost:5432/vidrieria_madero_db`

---

## 📁 Estructura del Proyecto

```
/vidrieria_project/
│
├── .git/                # Metadatos de control de versiones
├── .gitignore/          # Archivos y carpetas excluidos
├── .venv/               # Entorno Python virtual
├── .opencode/           # Configuración OpenCode
├── AGENTS.md           # Documentación del asistente
├── docker-compose.yml  # Configuración Docker
├── diagramas/          # Diagramas ER y casos de uso
│   ├── casos_de_uso.drawio
│   └── entidad_relacion.drawio
├── Docs/               # Documentación adicional
├── README.MD           # Descripción general
└── main.py             # Punto de entrada de la aplicación
```

---

## 🏗️ Módulos del Sistema

### 1. `/cotizador` - Núcleo de Cálculo

- **Datos de entrada:** Dimensiones (ancho, alto), tipo de ventana, tipo de cristal, zona de entrega
- **Fórmula de área:** $$\text{Área }(m^2) = \frac{\text{ancho (cm)} \times \text{alto (cm)}}{10000}$$
- **Cálculo de insumos:**
  - Vidrio: Ajustado por tipo, color y factor de merma
  - Aluminio: Tramos lineales de chambranas, rieles y marcos
  - Herrajes: Carretillas, seguros, empaques

### 2. `/auth` - Control de Acceso y Roles

- **Autenticación:** JWT
- **Administrador:** Control total catálogo precios, tarifas flete, costos instalación
- **Operador/Cotizador:** Ingresar medidas, cotizar, emitir PDFs (sin modificar precios base)

### 3. `/pdf` - Generación de Documentos

- Presupuestos formales desglosando: materiales, mano de obra, flete y total

---

## 📋 Reglas de Interacción

1. **Didáctico y paso a paso:** Priorizar entender conceptos sobre generar código masivo
2. **Validación de unidades:** Verificar coherencia entre centímetros y metros antes de operaciones matemáticas
3. **Modularidad estricta:** Separar lógica matemática de endpoints FastAPI y consultas a BD
4. **Idioma:** Código, comentarios y explicaciones siempre en español

---

## 🚀 Primeros Pasos

### Levantar el entorno:

```bash
# 1. Clonar o asegurar estar en el directorio
cd /ruta/vidrieria_project

# 2. Levantar base de datos Docker
docker-compose up -d

# 3. Crear y activar entorno virtual
python -m venv .venv
.\.venv\Scripts\activate

# 4. Instalar dependencias
pip install fastapi uvicorn sqlalchemy psycopg2-binary pydantic

# 5. Verificar conexión a BD
psql -h localhost -U admin -d vidrieria_madero_db
```

### Flujo de trabajo diario:

```bash
git status                    # Ver cambios
git pull origin develop       # Actualizar develop
# ... trabajar en el código ...
git add .                     # Preparar cambios
git commit -m "feat: ..."     # Commit con mensaje descriptivo
git push origin <rama>        # Subir al remoto
```

---

## 📦 Disponible también

- **github.md** - Instrucciones específicas de GitHub y flujo de ramas
- **diagramas/** - Diagramas ER y casos de uso en drawio
- **Docs/** - Documentación adicional del sistema