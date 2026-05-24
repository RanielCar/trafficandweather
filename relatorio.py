import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from docx import Document
from docx.shared import Inches

# ============================================================================
# 1. LEITURA ROBUSTA DO ARQUIVO CSV
# ============================================================================
# Tenta diferentes encodings e separadores para garantir a leitura correta do arquivo
file_path = "acidentesapi2.csv"  
encodings = ['utf-8', 'latin1', 'iso-8859-1']
separators = [',', ';']
df = None

for enc in encodings:
    for sep in separators:
        try:
            df = pd.read_csv(file_path, encoding=enc, delimiter=sep)
            print(f"Leitura OK | Encoding: {enc} | Separador: '{sep}'")
            break
        except:
            continue
    if df is not None:
        break

if df is None:
    raise Exception("Erro: não foi possível ler o arquivo. Verifique o nome e o formato.")

# ============================================================================
# 2. PREPARAÇÃO DAS COLUNAS PARA ANÁLISE
# ============================================================================
# Converte a coluna 'dia' para datetime e extrai informações temporais
df['dia'] = pd.to_datetime(df['dia'], errors='coerce')
df['horario'] = pd.to_datetime(df['horario'], format='%H:%M:%S', errors='coerce').dt.time
df['hora'] = pd.to_datetime(df['horario'], format='%H:%M:%S', errors='coerce').dt.hour

# Mapeia dias da semana em inglês para português 
dias_semana = {
    'Monday': 'Segunda-feira', 'Tuesday': 'Terça-feira', 'Wednesday': 'Quarta-feira',
    'Thursday': 'Quinta-feira', 'Friday': 'Sexta-feira', 'Saturday': 'Sábado',
    'Sunday': 'Domingo'
}
df['dia_semana'] = df['dia'].dt.day_name().map(dias_semana)

# Classifica o período do dia com base na hora
def periodo(h):
    if 6 <= h < 12:
        return 'Manhã (6h-12h)'
    elif 12 <= h < 18:
        return 'Tarde (12h-18h)'
    elif 18 <= h < 24:
        return 'Noite (18h-24h)'
    else:
        return 'Madrugada (0h-6h)'
df['periodo'] = df['hora'].apply(periodo)

# Mantém os termos originais de visibilidade e clima 
if 'visibilidade (texto)' in df.columns:
    df['visibilidade_cat'] = df['visibilidade (texto)'].str.lower()
else:
    df['visibilidade_cat'] = 'não informado'

if 'weathercode (clima)' in df.columns:
    df['clima'] = df['weathercode (clima)'].str.lower()
else:
    df['clima'] = 'não informado'

# Cria flags de gravidade e tipo de veículo
df['grave'] = (df['feridos_graves'] > 0) | (df['mortos'] > 0)   # Acidente com pelo menos um ferido grave ou morto
df['fatal'] = df['mortos'] > 0                                   # Acidente com pelo menos um óbito
df['eh_moto'] = df['tipo_veiculo'].str.contains('MOTOCICLETA|MOTONETA|MOTO', case=False, na=False)
df['eh_auto'] = df['tipo_veiculo'].str.contains('AUTOMÓVEL|CARRO', case=False, na=False)

# ============================================================================
# 3. CÁLCULO DAS RESPOSTAS PARA AS 10 PERGUNTAS
# ============================================================================
# P1: Horário com mais acidentes
hora_counts = df['hora'].value_counts().sort_index()
p1_hora = hora_counts.idxmax()
p1_qtd = hora_counts.max()

# P2: Dia da semana mais perigoso
dia_counts = df['dia_semana'].value_counts()
p2_dia = dia_counts.idxmax()
p2_qtd = dia_counts.max()

# P3: Período do dia com mais acidentes
periodo_counts = df['periodo'].value_counts()
p3_periodo = periodo_counts.idxmax()
p3_qtd = periodo_counts.max()

# P4: Horário de pico em condições de visibilidade baixa/muito baixa
vis_baixa = df[df['visibilidade_cat'].isin(['muito baixa', 'baixa'])]
if not vis_baixa.empty:
    p4_hora = vis_baixa['hora'].value_counts().idxmax()
    p4_qtd = vis_baixa['hora'].value_counts().max()
else:
    p4_hora = 'N/A'
    p4_qtd = 0

# P5: Comparação da proporção de motos e automóveis em dias chuvosos vs secos
chuvoso = df[df['precipitacao (mm)'] > 0]
seco = df[df['precipitacao (mm)'] == 0]
p5_moto_chuva = chuvoso['eh_moto'].mean() if len(chuvoso) > 0 else 0
p5_moto_seco = seco['eh_moto'].mean() if len(seco) > 0 else 0
p5_auto_chuva = chuvoso['eh_auto'].mean() if len(chuvoso) > 0 else 0
p5_auto_seco = seco['eh_auto'].mean() if len(seco) > 0 else 0

# P6: Faixa de temperatura com maior ocorrência
if 'temperatura (celsius °C)' in df.columns:
    temp_col = 'temperatura (celsius °C)'
else:
    temp_col = 'temperature'
temp_bins = [0, 10, 15, 20, 25, 30, 50]
temp_labels = ['<10°C', '10-15°C', '15-20°C', '20-25°C', '25-30°C', '>30°C']
df['temp_faixa'] = pd.cut(df[temp_col], bins=temp_bins, labels=temp_labels, right=False)
temp_counts = df['temp_faixa'].value_counts()
p6_faixa = temp_counts.idxmax()
p6_qtd = temp_counts.max()

# P7: Comparação da gravidade entre dias chuvosos e dias secos
p7_grave_chuva = chuvoso['grave'].mean() if len(chuvoso) > 0 else 0
p7_grave_seco = seco['grave'].mean() if len(seco) > 0 else 0

# P8: Visibilidade média em acidentes fatais vs não fatais (se disponível)
if 'visibilidade (m)' in df.columns:
    p8_vis_fatal = df[df['fatal']]['visibilidade (m)'].mean()
    p8_vis_nao_fatal = df[~df['fatal']]['visibilidade (m)'].mean()
else:
    p8_vis_fatal = p8_vis_nao_fatal = None

# P9: Condição meteorológica com mais acidentes totais
clima_counts = df['clima'].value_counts()
p9_clima = clima_counts.idxmax()
p9_qtd = clima_counts.max()

# P10: Condição meteorológica com maior taxa de acidentes fatais
taxa_fatal_por_clima = df.groupby('clima').apply(lambda x: x['fatal'].mean())
p10_clima = taxa_fatal_por_clima.idxmax()
p10_taxa = taxa_fatal_por_clima.max()

# ============================================================================
# 4. GERAÇÃO DOS GRÁFICOS
# ============================================================================
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (10, 5)

# Gráfico 1: Acidentes por hora do dia
fig1, ax1 = plt.subplots()
hora_counts.plot(kind='bar', ax=ax1, color='steelblue')
ax1.set_title('Acidentes por Hora do Dia')
ax1.set_xlabel('Hora')
ax1.set_ylabel('Número de acidentes')
plt.tight_layout()
plt.savefig('p1_acidentes_por_hora.png')
plt.close(fig1)

# Gráfico 2: Acidentes por dia da semana
fig2, ax2 = plt.subplots()
dia_counts.plot(kind='bar', ax=ax2, color='orange')
ax2.set_title('Acidentes por Dia da Semana')
ax2.set_xlabel('Dia da semana')
ax2.set_ylabel('Número de acidentes')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('p2_acidentes_por_dia.png')
plt.close(fig2)

# Gráfico 3: Acidentes por período do dia
fig3, ax3 = plt.subplots()
periodo_counts.plot(kind='bar', ax=ax3, color='green')
ax3.set_title('Acidentes por Período do Dia')
ax3.set_xlabel('Período')
ax3.set_ylabel('Número de acidentes')
plt.tight_layout()
plt.savefig('p3_acidentes_por_periodo.png')
plt.close(fig3)

# Gráfico 4: Acidentes com visibilidade baixa por hora (se houver dados)
if not vis_baixa.empty:
    fig4, ax4 = plt.subplots()
    vis_baixa['hora'].value_counts().sort_index().plot(kind='bar', ax=ax4, color='darkblue')
    ax4.set_title('Acidentes com Visibilidade Baixa/Muito Baixa por Hora')
    ax4.set_xlabel('Hora')
    ax4.set_ylabel('Número de acidentes')
    plt.tight_layout()
    plt.savefig('p4_visibilidade_baixa_hora.png')
    plt.close(fig4)

# Gráfico 5: Proporção de motos vs automóveis em dias chuvosos e secos
fig5, ax5 = plt.subplots()
categorias = ['Com chuva', 'Sem chuva']
motos = [p5_moto_chuva * 100, p5_moto_seco * 100]
autos = [p5_auto_chuva * 100, p5_auto_seco * 100]
x = range(len(categorias))
width = 0.35
ax5.bar([i - width/2 for i in x], motos, width, label='Motocicletas', color='red')
ax5.bar([i + width/2 for i in x], autos, width, label='Automóveis', color='blue')
ax5.set_ylabel('Proporção (%)')
ax5.set_title('Proporção de Acidentes com Motos e Automóveis')
ax5.set_xticks(x)
ax5.set_xticklabels(categorias)
ax5.legend()
plt.tight_layout()
plt.savefig('p5_motos_vs_autos.png')
plt.close(fig5)

# Gráfico 6: Acidentes por faixa de temperatura
fig6, ax6 = plt.subplots()
temp_counts.plot(kind='bar', ax=ax6, color='teal')
ax6.set_title('Acidentes por Faixa de Temperatura')
ax6.set_xlabel('Temperatura')
ax6.set_ylabel('Número de acidentes')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('p6_temperatura.png')
plt.close(fig6)

# Gráfico 7: Comparação da gravidade entre chuva e sem chuva
fig7, ax7 = plt.subplots()
ax7.bar(['Com chuva', 'Sem chuva'], [p7_grave_chuva*100, p7_grave_seco*100], color=['blue', 'gray'])
ax7.set_ylabel('Taxa de acidentes graves (%)')
ax7.set_title('Comparação da Gravidade - Chuva vs Sem Chuva')
plt.tight_layout()
plt.savefig('p7_gravidade_chuva.png')
plt.close(fig7)

# Gráfico 9: Top 10 condições meteorológicas com mais acidentes
fig9, ax9 = plt.subplots()
clima_counts.head(10).plot(kind='bar', ax=ax9, color='purple')
ax9.set_title('Condições Meteorológicas com Mais Acidentes (top 10)')
ax9.set_xlabel('Clima')
ax9.set_ylabel('Número de acidentes')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('p9_clima_total.png')
plt.close(fig9)

# Gráfico 10: Top 10 condições meteorológicas com maior taxa de acidentes fatais
fig10, ax10 = plt.subplots()
taxa_fatal_por_clima.sort_values(ascending=False).head(10).plot(kind='bar', ax=ax10, color='darkred')
ax10.set_title('Taxa de Acidentes Fatais por Condição Meteorológica')
ax10.set_xlabel('Clima')
ax10.set_ylabel('Proporção de acidentes fatais (%)')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('p10_taxa_fatal_clima.png')
plt.close(fig10)

# ============================================================================
# 5. CRIAÇÃO DO RELATÓRIO EM WORD (.DOCX)
# ============================================================================
doc = Document()
doc.add_heading('Influência das Condições Meteorológicas e Temporais em Acidentes Rodoviários', 0)

# Seção 1: Visão Geral
doc.add_heading('1. Visão Geral', level=1)
doc.add_paragraph('Período analisado: 01/01/2026 a 31/03/2026')
doc.add_paragraph(f'Total de acidentes registrados: {len(df)}')
doc.add_paragraph(f'Acidentes com vítimas fatais: {df["fatal"].sum()}')
doc.add_paragraph(f'Total de óbitos: {df["mortos"].sum()}')
doc.add_paragraph(f'Total de feridos graves: {df["feridos_graves"].sum()}')
doc.add_paragraph(f'Total de feridos leves: {df["feridos_leves"].sum()}')

# Seção 2: Lista das 10 perguntas
doc.add_heading('2. As 10 Perguntas Respondidas', level=1)
perguntas = [
    "1. Qual é o horário com mais acidentes?",
    "2. Qual o dia da semana mais perigoso?",
    "3. Em que período ocorre mais acidente: manhã, tarde, noite ou madrugada?",
    "4. Qual o horário de pico para acidentes com visibilidade muito baixa ou baixa?",
    "5. A precipitação influencia mais acidentes com motos do que com automóveis?",
    "6. Em que faixa de temperatura ocorrem mais acidentes?",
    "7. Acidentes com chuva são mais graves do que em dia claro?",
    "8. Qual a visibilidade média em acidentes fatais versus não fatais?",
    "9. Qual condição meteorológica tem o maior número total de acidentes registrados?",
    "10. Qual condição meteorológica apresenta a maior taxa de acidentes fatais?"
]
for p in perguntas:
    doc.add_paragraph(p, style='List Bullet')

# Seção 3: Respostas e Gráficos
doc.add_heading('3. Respostas e Gráficos', level=1)

# Resposta P1
doc.add_heading('P1: Horário com mais acidentes', level=2)
doc.add_paragraph(f'O horário com maior número de acidentes é {p1_hora:02d}:00, com {p1_qtd} ocorrências.')
doc.add_picture('p1_acidentes_por_hora.png', width=Inches(6))

# Resposta P2
doc.add_heading('P2: Dia da semana mais perigoso', level=2)
doc.add_paragraph(f'O dia da semana com mais acidentes é {p2_dia}, com {p2_qtd} acidentes.')
doc.add_picture('p2_acidentes_por_dia.png', width=Inches(6))

# Resposta P3
doc.add_heading('P3: Período do dia com mais acidentes', level=2)
doc.add_paragraph(f'O período com maior concentração de acidentes é {p3_periodo}, com {p3_qtd} ocorrências.')
doc.add_picture('p3_acidentes_por_periodo.png', width=Inches(6))

# Resposta P4
doc.add_heading('P4: Horário de pico para visibilidade baixa/muito baixa', level=2)
if p4_hora != 'N/A':
    doc.add_paragraph(f'Em condições de visibilidade baixa ou muito baixa, o horário de pico é {p4_hora:02d}:00, com {p4_qtd} acidentes.')
else:
    doc.add_paragraph('Não foram registrados acidentes com visibilidade baixa ou muito baixa.')
if not vis_baixa.empty:
    doc.add_picture('p4_visibilidade_baixa_hora.png', width=Inches(6))

# Resposta P5
doc.add_heading('P5: Influência da precipitação em acidentes com motos vs automóveis', level=2)
doc.add_paragraph(f'Em dias com chuva, a proporção de acidentes envolvendo motos é de {p5_moto_chuva:.1%}, enquanto em dias secos é de {p5_moto_seco:.1%}.')
doc.add_paragraph(f'Para automóveis: {p5_auto_chuva:.1%} com chuva, {p5_auto_seco:.1%} sem chuva.')
doc.add_picture('p5_motos_vs_autos.png', width=Inches(6))

# Resposta P6
doc.add_heading('P6: Faixa de temperatura com mais acidentes', level=2)
doc.add_paragraph(f'A faixa de temperatura com maior número de acidentes é {p6_faixa}, com {p6_qtd} ocorrências.')
doc.add_picture('p6_temperatura.png', width=Inches(6))

# Resposta P7
doc.add_heading('P7: Acidentes com chuva são mais graves?', level=2)
doc.add_paragraph(f'Taxa de acidentes graves (feridos graves ou mortos) em dias chuvosos: {p7_grave_chuva:.1%}')
doc.add_paragraph(f'Taxa em dias sem chuva: {p7_grave_seco:.1%}')
if p7_grave_chuva > p7_grave_seco:
    doc.add_paragraph('Conclusão: Acidentes com chuva são mais graves.')
else:
    doc.add_paragraph('Conclusão: Acidentes sem chuva são mais graves.')
doc.add_picture('p7_gravidade_chuva.png', width=Inches(6))

# Resposta P8
doc.add_heading('P8: Visibilidade média em acidentes fatais vs não fatais', level=2)
if p8_vis_fatal is not None:
    doc.add_paragraph(f'Visibilidade média em acidentes fatais: {p8_vis_fatal:.0f} metros')
    doc.add_paragraph(f'Visibilidade média em acidentes não fatais: {p8_vis_nao_fatal:.0f} metros')
    if p8_vis_fatal < p8_vis_nao_fatal:
        doc.add_paragraph('Conclusão: Acidentes fatais ocorrem com visibilidade significativamente pior.')
    else:
        doc.add_paragraph('Conclusão: Não há diferença expressiva na visibilidade.')
else:
    doc.add_paragraph('Coluna de visibilidade numérica não disponível no arquivo.')

# Resposta P9
doc.add_heading('P9: Condição meteorológica com mais acidentes totais', level=2)
doc.add_paragraph(f'A condição com maior número de acidentes é {p9_clima}, com {p9_qtd} ocorrências.')
doc.add_picture('p9_clima_total.png', width=Inches(6))

# Resposta P10
doc.add_heading('P10: Condição meteorológica com maior taxa de acidentes fatais', level=2)
doc.add_paragraph(f'A condição que apresenta a maior proporção de acidentes fatais é {p10_clima}, com {p10_taxa:.1%} dos acidentes sob essa condição resultando em morte.')
doc.add_picture('p10_taxa_fatal_clima.png', width=Inches(6))

# Salva o documento
doc.save('relatoriotop10.docx')
print("Relatório gerado: relatoriotop10.docx")