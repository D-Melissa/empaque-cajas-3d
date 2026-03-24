import streamlit as st
import plotly.graph_objects as go
from py3dbp import Packer, Bin, Item
import random
import json
import os

# Configuración de la página
st.set_page_config(page_title="Organizador de Cajas 3D", layout="wide")
st.title("📦 Organizador Óptimo de Cajas de Zapatos en 3D")

# ---- GESTIÓN DE PRESETS (MEMORIA) ----
PRESETS_FILE = "presets.json"

def load_presets():
    # Si existe el archivo, carga los presets guardados. Si no, crea unos por defecto.
    if os.path.exists(PRESETS_FILE):
        with open(PRESETS_FILE, "r") as f:
            return json.load(f)
    return {
        "Caja Zapatos Mujer": {"w": 30.0, "h": 20.0, "d": 10.0},
        "Caja Zapatos Hombre": {"w": 35.0, "h": 25.0, "d": 13.0},
        "Caja Botas": {"w": 40.0, "h": 30.0, "d": 15.0}
    }

def save_presets(presets):
    with open(PRESETS_FILE, "w") as f:
        json.dump(presets, f)

presets = load_presets()

# ---- INTERFAZ DE ENTRADA DE DATOS ----
st.sidebar.header("1. Medidas de la Caja Grande")
bin_w = st.sidebar.number_input("Ancho (X)", min_value=1.0, value=100.0)
bin_h = st.sidebar.number_input("Alto (Y)", min_value=1.0, value=100.0)
bin_d = st.sidebar.number_input("Profundidad (Z)", min_value=1.0, value=100.0)

# ---- SECCIÓN DE PRESETS ----
st.sidebar.header("2. Biblioteca de Cajas")

# Elegir de la biblioteca
preset_choice = st.sidebar.selectbox("Cargar caja guardada:", ["-- Seleccionar --"] + list(presets.keys()))

if 'box_types' not in st.session_state:
    st.session_state.box_types = []

if preset_choice != "-- Seleccionar --":
    if st.sidebar.button(f"➕ Añadir '{preset_choice}' al empaque"):
        p = presets[preset_choice]
        st.session_state.box_types.append({
            "name": preset_choice, "w": p["w"], "h": p["h"], "d": p["d"], "q": 1,
            "color": f"#{random.randint(0, 0xFFFFFF):06x}"
        })

# Guardar nuevo preset
with st.sidebar.expander("💾 Crear y guardar nueva caja"):
    new_name = st.text_input("Nombre (ej. Caja de Niños)")
    c1, c2, c3 = st.columns(3)
    nw = c1.number_input("Ancho", min_value=1.0, value=15.0, key="nw")
    nh = c2.number_input("Alto", min_value=1.0, value=10.0, key="nh")
    nd = c3.number_input("Prof", min_value=1.0, value=25.0, key="nd")
    if st.button("Guardar en Biblioteca"):
        if new_name:
            presets[new_name] = {"w": nw, "h": nh, "d": nd}
            save_presets(presets)
            st.success("¡Guardado!")
            st.rerun() # Recarga para actualizar la lista
        else:
            st.error("Por favor ingresa un nombre.")

# ---- LISTA DE CAJAS A EMPACAR ----
st.sidebar.header("3. Cajas a Empacar")

def add_custom_box():
    st.session_state.box_types.append({
        "name": f"Personalizada {len(st.session_state.box_types)+1}",
        "w": 10.0, "h": 10.0, "d": 20.0, "q": 1, 
        "color": f"#{random.randint(0, 0xFFFFFF):06x}"
    })

st.sidebar.button("➕ Añadir caja manual sin guardar", on_click=add_custom_box)

# Mostrar y editar las cajas añadidas
for i, box in enumerate(st.session_state.box_types):
    st.sidebar.markdown(f"**{box['name']}**")
    col1, col2, col3, col4 = st.sidebar.columns(4)
    box["w"] = col1.number_input("Ancho", min_value=1.0, value=float(box["w"]), key=f"w_{i}")
    box["h"] = col2.number_input("Alto", min_value=1.0, value=float(box["h"]), key=f"h_{i}")
    box["d"] = col3.number_input("Prof", min_value=1.0, value=float(box["d"]), key=f"d_{i}")
    box["q"] = col4.number_input("Cant", min_value=1, value=int(box["q"]), key=f"q_{i}")

# ---- LÓGICA DE EMPAQUETADO ----
def pack_boxes():
    for i, box in enumerate(st.session_state.box_types):
        box_dims = sorted([box["w"], box["h"], box["d"]])
        bin_dims = sorted([bin_w, bin_h, bin_d])
        if box_dims[0] > bin_dims[0] or box_dims[1] > bin_dims[1] or box_dims[2] > bin_dims[2]:
            st.error(f"❌ La caja '{box['name']}' no cabe en el contenedor ni siquiera estando vacía.")
            return []

    pending_items = []
    for i, box in enumerate(st.session_state.box_types):
        for j in range(int(box["q"])):
            pending_items.append({
                "id": f"{box['name']}|{box['color']}|{j}", 
                "w": box["w"], "h": box["h"], "d": box["d"]
            })

    packed_bins = []
    bin_count = 1
    
    while len(pending_items) > 0:
        packer = Packer()
        packer.add_bin(Bin(f'Contenedor {bin_count}', bin_w, bin_h, bin_d, 99999))
        
        for item_data in pending_items:
            packer.add_item(Item(item_data["id"], item_data["w"], item_data["h"], item_data["d"], 0))
            
        packer.pack()
        current_bin = packer.bins[0]
        
        if len(current_bin.items) == 0:
            st.error("❌ Error grave: Se detectaron cajas imposibles de empacar.")
            break
            
        packed_bins.append(current_bin)
        
        packed_ids = [item.name for item in current_bin.items]
        pending_items = [item for item in pending_items if item["id"] not in packed_ids]
        
        bin_count += 1

    return packed_bins

# ---- VISUALIZACIÓN 3D ----
def draw_3d_mesh(b, layer_height_limit):
    fig = go.Figure()
    
    fig.add_trace(go.Mesh3d(
        x=[0, bin_w, bin_w, 0, 0, bin_w, bin_w, 0],
        y=[0, 0, bin_h, bin_h, 0, 0, bin_h, bin_h],
        z=[0, 0, 0, 0, bin_d, bin_d, bin_d, bin_d],
        i=[7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2],
        j=[3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3],
        k=[0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6],
        opacity=0.1, color='gray', name='Contenedor principal', hoverinfo='skip'
    ))

    for item in b.items:
        x, y, z = item.position
        w, h, d = item.get_dimension()
        
        if y >= layer_height_limit:
            continue
            
        parts = item.name.split("|")
        name = parts[0]
        color = parts[1]
        
        X = [x, x+w, x+w, x, x, x+w, x+w, x]
        Y = [y, y, y+h, y+h, y, y, y+h, y+h]
        Z = [z, z, z, z, z+d, z+d, z+d, z+d]
        
        fig.add_trace(go.Mesh3d(
            x=X, y=Y, z=Z,
            i=[7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2],
            j=[3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3],
            k=[0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6],
            opacity=0.9, color=color, name=name,
            hovertemplate=f"<b>{name}</b><br>Pos: ({x}, {y}, {z})<br>Dim: {w}x{h}x{d}<extra></extra>"
        ))
        
        for i, j in [(0,1), (1,2), (2,3), (3,0), (4,5), (5,6), (6,7), (7,4), (0,4), (1,5), (2,6), (3,7)]:
            fig.add_trace(go.Scatter3d(
                x=[X[i], X[j]], y=[Y[i], Y[j]], z=[Z[i], Z[j]],
                mode='lines', line=dict(color='black', width=2), showlegend=False, hoverinfo='skip'
            ))

    fig.update_layout(
        scene=dict(
            xaxis=dict(title='Ancho (X)', range=[0, bin_w]),
            yaxis=dict(title='Alto (Y)', range=[0, bin_h]),
            zaxis=dict(title='Profundidad (Z)', range=[0, bin_d]),
            aspectmode='data'
        ),
        margin=dict(l=0, r=0, b=0, t=0),
        height=700
    )
    return fig

# ---- EJECUCIÓN PRINCIPAL ----
if st.sidebar.button("🚀 Calcular Orden Óptimo", use_container_width=True):
    if len(st.session_state.box_types) == 0:
        st.warning("Por favor, añade al menos una caja a empacar.")
    else:
        with st.spinner('Calculando la mejor combinación...'):
            bins = pack_boxes()
            if bins:
                st.session_state.bins = bins

if 'bins' in st.session_state and len(st.session_state.bins) > 0:
    st.success(f"✅ Cálculo completado. Se usaron {len(st.session_state.bins)} contenedor(es).")
    
    bin_names = [b.name for b in st.session_state.bins]
    selected_bin_name = st.selectbox("Selecciona el contenedor a visualizar:", bin_names)
    selected_bin = next(b for b in st.session_state.bins if b.name == selected_bin_name)
    
    colA, colB = st.columns([1, 3])
    
    with colA:
        st.write("### 📊 Estadísticas")
        
        # Cálculo de eficiencia
        bin_vol = bin_w * bin_h * bin_d
        used_vol = sum([float(item.width * item.height * item.depth) for item in selected_bin.items])
        used_pct = (used_vol / bin_vol) * 100 if bin_vol > 0 else 0
        free_pct = 100 - used_pct
        
        st.metric(label="Espacio Ocupado", value=f"{used_pct:.1f}%")
        st.metric(label="Espacio Libre (Sobrante)", value=f"{free_pct:.1f}%")
        st.metric(label="Cajas en este contenedor", value=f"{len(selected_bin.items)}")
        
        st.write("---")
        st.write("### 🔍 Filtrar por Capa")
        y_positions = sorted(list(set([item.position[1] for item in selected_bin.items])))
        if not y_positions: y_positions = [0]
        
        layer_index = st.slider("Altura de la capa a mostrar:", 0, len(y_positions), len(y_positions))
        if layer_index < len(y_positions):
            layer_height_limit = y_positions[layer_index] + 0.1
        else:
            layer_height_limit = bin_h + 1
            
    with colB:
        st.plotly_chart(draw_3d_mesh(selected_bin, layer_height_limit), use_container_width=True)

        ###Dio mio aiudame con este codigoooooooooooooooooooooooooooooo, run con: streamlit run app.py