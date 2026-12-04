import streamlit as st
import pandas as pd

st.set_page_config(page_title="Ordenamento Pesqueiro - INI 10/2011", layout="wide")

# 1. Carregamento dos dados com cache do Streamlit
@st.cache_data
def carregar_dados():
    base_path = "INI 10_2011_.xlsx"
    portarias_path = "INI-to-cod.xlsx"

    # Leitura
    df_mod = pd.read_excel(base_path, sheet_name="modalidades")
    df_port = pd.read_excel(portarias_path, sheet_name="portarias")
    df_det = pd.read_excel(portarias_path, sheet_name="detalhamento")

    # Tratamento df_mod_raw
    df_mod['Cod INI10.2011'] = df_mod['Cod INI10.2011'].astype(str).str.strip()
    df_mod.loc[df_mod['Modalidade'] == 'Espinhel vertical/Covos', 'Cod INI10.2011'] = '1.10'
    df_mod.drop(index=8, inplace=True, errors='ignore')

    # Tratamento df_portarias
    if 'Unnamed: 11' in df_port.columns:
        df_port.drop(columns=['Unnamed: 11'], inplace=True)
    df_port.fillna('', inplace=True)
    df_port['CodINI10-2011'] = df_port['CodINI10-2011'].astype(str)

    # Tratamento df_detalhamento corrigindo o erro de conversão de data
    #df_det.fillna('', inplace=True)
    colunas_data = ['Início_defeso', 'fim_defeso', 'inicio_temporada_pesca', 'fim_temporada_pesca']
    for col in colunas_data:
        if col in df_det.columns:
            datas_convertidas = pd.to_datetime(df_det[col], errors='coerce')
            df_det[col] = datas_convertidas.apply(lambda x: x.strftime('%d/%m') if pd.notnull(x) else '')

    return df_mod, df_port, df_det

try:
    df_mod_raw, df_portarias, df_detalhamento = carregar_dados()
except Exception as e:
    st.error(f"Erro ao carregar arquivos do Google Drive: {e}")
    st.stop()

# 2. Funções de correspondência auxiliares
def contem_codigo(celula, busca):
    if not celula:
        return False
    codigos = [c.strip() for c in str(celula).split(',')]
    return busca in codigos

def gerar_resultado(modalidade):
    df_resultado = df_portarias[df_portarias['CodINI10-2011'].apply(lambda x: contem_codigo(x, modalidade))]
    return df_resultado

# 3. Interface da aplicação no Streamlit
st.title("🔍 Consulta de Regulamentação e Atos Normativos")
st.markdown("Consulte as portarias e detalhamentos de ordenamento pesqueiro com base na **INI 10/2011**.")

# Menu de navegação/tipo de busca na barra lateral
tipo_busca = st.sidebar.radio(
    "Escolha o método de busca:",
    ["Por Espécie-Alvo", "Por Código INI"]
)

codigos_modalidades = []
df_selecionado = pd.DataFrame()

if tipo_busca == "Por Espécie-Alvo":
    sp_alvo = sorted(df_mod_raw['Espécie-alvo'].dropna().unique().tolist())
    especie_selecionada = st.selectbox(
        "Selecione a Espécie-Alvo:",
        options=sp_alvo
    )
    if especie_selecionada:
        df_selecionado = df_mod_raw[df_mod_raw['Espécie-alvo'] == especie_selecionada]
        codigos_modalidades = df_selecionado['Cod INI10.2011'].unique()

else:  # Por Código INI
    codigo_busca = st.text_input("Digite o Código INI (ex: 3.8):", value="").strip()
    if codigo_busca:
        df_selecionado = df_mod_raw[df_mod_raw['Cod INI10.2011'].apply(lambda x: contem_codigo(x, codigo_busca))]
        codigos_modalidades = [codigo_busca] if not df_selecionado.empty else []
        if df_selecionado.empty:
            st.warning(f"Nenhuma modalidade encontrada para o código INI '{codigo_busca}' em df_mod_raw, mas faremos a busca nas portarias.")
            codigos_modalidades = [codigo_busca]

# Exibição dos resultados se houver códigos identificados
if len(codigos_modalidades) > 0:
    if not df_selecionado.empty:
        st.subheader("📌 Modalidades Identificadas")
        
        # Exibição de cada modalidade encontrada no formato de duas colunas (Chave / Valor)
        for idx, row in df_selecionado.iterrows():
            st.markdown(f"### Modalidade Código: {row['Cod INI10.2011']}")
            
            # Mapeamento de campos amigáveis
            campos = {
                "Código INI 10/2011": row.get('Cod INI10.2011', ''),
                "Método": row.get('Método', ''),
                "Modalidade": row.get('Modalidade', ''),
                "Outras Definições Regionais": row.get('Outras definições regionais', ''),
                "Espécie-Alvo": row.get('Espécie-alvo', ''),
                "Captura Incidental": row.get('Captura incidental', ''),
                "Fauna Acompanhante": row.get('Fauna Acompanhante', ''),
                "Autorização Complementar": row.get('Autorização complementar', ''),
                "Espécies Autorização Complementar": row.get('Especies autorizacao complementar', ''),
                "Área de Operação": row.get('Área de operação', '')
            }
            
            for label, valor in campos.items():
                if pd.notnull(valor) and str(valor).strip() != '':
                    col1, col2 = st.columns([1, 3])
                    col1.markdown(f"**{label}**")
                    col2.write(str(valor))
            st.markdown("--- ")

    # Busca e consolida todas as portarias aplicáveis
    resultados_lista = []
    for cod in codigos_modalidades:
        df_temp = gerar_resultado(cod)
        resultados_lista.append(df_temp)

    if resultados_lista and any(not d.empty for d in resultados_lista):
        df_teste = pd.concat(resultados_lista).drop_duplicates(subset=['id'])

        st.subheader("📄 Atos Normativos Relacionados (Portarias)")
        st.dataframe(df_teste[['id', 'Portaria', 'Ementa', 'tipo_ato', 'link']])

        # Filtra o detalhamento operacional pelas portarias encontradas
        df_det_filtrado = df_detalhamento[df_detalhamento['id'].isin(df_teste['id'])]

        st.subheader("🗓️ Detalhamento do Ordenamento (Defesos e Temporadas)")
        if not df_det_filtrado.empty:
            st.dataframe(df_det_filtrado[[
                'id', 'Normativa', 'Espécie', 'Início_defeso', 'fim_defeso',
                'inicio_temporada_pesca', 'fim_temporada_pesca', 'Região'
            ]])
        else:
            st.info("Nenhum detalhamento de defeso cadastrado para essas portarias.")
    else:
        st.info("Nenhuma portaria relacionada encontrada para o(s) código(s) selecionado(s).")
