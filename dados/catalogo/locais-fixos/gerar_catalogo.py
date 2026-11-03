"""Gera CSVs e Excel a partir da origem preservada e das fontes públicas arquivadas.

Dependências: beautifulsoup4, openpyxl. Não realiza acesso à rede.
Executar: python gerar_catalogo.py
"""
from pathlib import Path
import csv
import json
import re
import unicodedata
from collections import Counter
from bs4 import BeautifulSoup
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
DATA = '2026-11-03'
ORG = 'https://www.ibram.df.gov.br/organizacao-administrativa-das-unidades-de-conservacao'
HOURS = 'https://www.ibram.df.gov.br/horario-de-funcionamento-dos-parques-ecologicos-do-df/'
LIST = 'https://www.ibram.df.gov.br/listagem-de-unidades-de-conservacao/'
GUIDE = 'https://biblioteca.cl.df.gov.br/dspace/bitstream/123456789/581/1/GUIA-DE-PARQUES%20do%20DF.pdf'

def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()).strip()

def clean(s):
    return re.sub(r'\s+', ' ', str(s or '')).strip()

def soup(name):
    return BeautifulSoup((BASE/'fontes'/name).read_text(), 'html.parser')

with (BASE/'origem.csv').open(encoding='utf-8-sig', newline='') as f:
    reader = csv.DictReader(f)
    COLS = reader.fieldnames
    original = list(reader)
assert len(COLS) == 24
rows = {r['id_passeio']: dict(r) for r in original}
evidence, excluded, candidates = [], [], []
reviewed = set()
new_ids = []
next_id = max(int(r['id_passeio'].split('-')[1]) for r in original) + 1

def log(id, field, value, url, note='', method='consulta_fonte_publica'):
    evidence.append(dict(id_passeio=id, nome=rows.get(id, {}).get('nome', ''), campo=field,
                         valor=value, fonte_url=url, data_consulta=DATA, metodo=method, observacao=note))

for r in rows.values():
    # As marcações de validação da origem não equivalem a uma nova consulta.
    r['status_verificacao'] = 'pendente'
    r['data_verificacao'] = ''
    r['verificacao_horario_preco'] = ('ORIGEM NÃO REVALIDADA NESTA PESQUISA. ' + r['verificacao_horario_preco'])

removed = rows.pop('PSS-020')
excluded.append(dict(id_passeio='PSS-020', nome=removed['nome'], motivo='Atividade recorrente de fechamento de via para lazer; excluída pelo critério de lugares fixos. Registro original preservado em origem.csv.', fonte_url=removed['fonte_url']))

def add(name):
    global next_id
    id = f'PSS-{next_id:03d}'
    next_id += 1
    r = dict.fromkeys(COLS, '')
    r.update(id_passeio=id, nome=name, ra_confirmada='nao', preco_status='nao_confirmado', status_verificacao='parcial')
    rows[id] = r
    new_ids.append(id)
    return id

def update(id, values, url, note='', fontes_por_campo=None):
    r = rows[id]
    for k, v in values.items():
        assert k in COLS, k
        r[k] = str(v)
        log(id, k, str(v), (fontes_por_campo or {}).get(k, url), note)
    urls = r['fonte_url'].split(' | ') if id in reviewed and r['fonte_url'] else []
    if url not in urls:
        urls.append(url)
    r['fonte_url'] = ' | '.join(urls)
    r['data_verificacao'] = DATA
    r['status_verificacao'] = 'parcial'
    if id not in reviewed:
        r['verificacao_horario_preco'] = 'CONSULTA OFICIAL PARCIAL EM ' + DATA + '. Ver aba Evidencias para os campos efetivamente consultados. Campos herdados não são automaticamente confirmados.'
    if note and note not in r['verificacao_horario_preco']:
        r['verificacao_horario_preco'] += ' ' + note
    reviewed.add(id)

# Resumos próprios: os dados de localização e horário vêm das tabelas oficiais.
PARKS = {
    'Parque Distrital do Gama': ('Gama', 'Cerrado e corredeiras do Ribeirão do Gama, conhecido como Prainha; visitação com finalidade educativa e científica.', None),
    'Parque Ecológico do Gama': ('Gama', 'Área verde com trilhas e espaços para exercícios no Gama.', None),
    'Estação Ecológica Águas Emendadas': ('Planaltina', 'Área de conservação destinada a pesquisa e educação ambiental; acesso sujeito a autorização.', None),
    'Parque Ecológico Olhos D´água': ('Plano Piloto', 'Parque da Asa Norte com lagoa, pistas e áreas de observação da natureza.', 'PSS-033'),
    'Parque Ecológico Ezechias Heringer': ('Guará', 'Parque do Guará com trilhas, ciclovia e espaços de lazer.', None),
    'Parque Ecológico Sucupira': ('Planaltina', 'Parque com trilhas, quadras de areia e espaços de lazer em Planaltina.', None),
    'Parque Ecológico Asa Sul': ('Plano Piloto', 'Área de Cerrado na Asa Sul com trilhas, quadras e espaços de lazer.', None),
    'Parque Ecológico Saburo Onoyama': ('Taguatinga', 'Área verde de Taguatinga Sul com trilhas e equipamentos de lazer.', None),
    'Parque Ecológico dos Jequitibás': ('Sobradinho', 'Parque com mata junto ao ribeirão, trilhas e equipamentos de lazer em Sobradinho.', None),
    'Monumento Natural Dom Bosco': ('Lago Sul', 'Área protegida que abriga a Ermida Dom Bosco e trilhas junto ao Lago Paranoá.', 'PSS-023'),
    'Parque Ecológico Águas Claras': ('Águas Claras', 'Parque com lagos, pistas e equipamentos de lazer em Águas Claras.', 'PSS-026'),
    'Parque Ecológico do Tororó': ('Jardim Botânico', 'Parque com ciclovia e trilhas no Tororó, distinto do Parque Distrital Salto do Tororó.', None),
    'Parque Ecológico do Lago Norte': ('Lago Norte', 'Parque linear na orla do lago, com pistas e estrutura para atividades inclusivas.', 'PSS-082'),
    'Parque Ecológico Veredinha': ('Brazlândia', 'Área verde com nascentes e trilhas na região central de Brazlândia.', None),
    'Parque Ecológico do Paranoá': ('Paranoá', 'Parque que preserva a memória da antiga Vila Paranoá e reúne pistas e espaços esportivos.', None),
    'Parque Ecológico do Cortado': ('Taguatinga', 'Parque de Taguatinga Norte com nascentes, trilhas e passarela para observação da natureza.', None),
    'Parque Ecológico Três Meninas': ('Samambaia', 'Parque de Samambaia com construções históricas, trilhas e espaços esportivos.', None),
    'Parque Ecológico do Riacho Fundo': ('Riacho Fundo', 'Área protegida com trilhas educativas e nascentes do córrego Riacho Fundo.', None),
    'Parque Ecológico Areal': ('Arniqueira', 'Área verde com equipamentos de lazer e esportes no Areal.', None),
    'Parque Distrital Bernardo Sayão': ('Lago Sul', 'Área protegida com remanescentes de Cerrado e nascentes no Lago Sul.', None),
}
park_ids = {}
for button in soup('ibram_organizacao.html').select('button[aria-controls]'):
    title = button.select_one('.panel-title')
    if not title:
        continue
    name = clean(title.get_text(' ', strip=True))
    if name not in PARKS:
        continue
    ra, desc, id = PARKS[name]
    content = button.find_next_sibling('div')
    table = content.find('table')
    cells = [clean(tr.get_text(' ', strip=True)) for tr in table.find_all('tr')]
    if name.startswith('Estação'):
        candidates.append(dict(nome=name, regiao_administrativa=ra, fonte_url=ORG,
            motivo='Visitação turística espontânea não confirmada; unidade de proteção integral destinada a pesquisa e educação.', dados_localizados=' | '.join(c for c in cells if c.startswith(('Localização', 'Horário', 'E-mail')))))
        continue
    id = id or add(name)
    park_ids[norm(name)] = id
    location = next(x.removeprefix('Localização').strip() for x in cells if x.startswith('Localização'))
    hours = next(x.removeprefix('Horário de funcionamento').strip() for x in cells if x.startswith('Horário de funcionamento'))
    values = dict(descricao_curta=desc, categoria='Natureza, Ar livre', ambiente='ao_ar_livre', regiao_administrativa=ra,
                  ra_confirmada='sim', endereco=location, horarios=hours)
    # Adequação editorial somente quando a própria fonte descreve equipamento infantil.
    if re.search(r'playground|parquinho|parque infantil', cells[0], re.I):
        values['adequado_criancas'] = 'sim'
    if id in new_ids:
        values['publico'] = 'familia, casal, grupo_amigos, sozinho'
    access = {
        'PSS-033': 'A fonte informa infraestrutura para pessoas com dificuldade de locomoção; confirmar condições do trajeto desejado.',
        'PSS-023': 'Sinalização tátil, banheiros, bebedouros e rampas de acesso, segundo o Brasília Ambiental.',
        'PSS-026': 'Calçadas com rampas, trilhas e banheiros com barras e espaço para cadeira de rodas, segundo o Brasília Ambiental.',
        'PSS-082': 'Rampas, piso tátil, braile e sanitários adaptados, segundo o Brasília Ambiental.',
    }
    if id in access:
        values['acessibilidade'] = access[id]
    elif 'Saburo' in name:
        values['acessibilidade'] = 'A fonte descreve trilhas adaptadas e banheiros acessíveis; confirmar condições atuais.'
    email = next((x.removeprefix('E-mail').strip() for x in cells if x.startswith('E-mail')), '')
    email = re.search(r'[\w.-]+@[\w.-]+', email)
    note = 'Preço não informado nesta página; não presumir gratuidade.'
    if email:
        note += ' Contato público da gestão: ' + email.group(0) + '.'
    if name == 'Parque Distrital do Gama':
        note += ' A fonte limita a visitação a finalidades educativas e de pesquisa; consultar a gestão antes da visita.'
    update(id, values, ORG, note)

# A tabela de horários oferece parques que não têm ficha própria na página acima.
extra_hours = {
    norm('Parque Ecológico do Anfiteatro Natural do Lago Sul'): ('Lago Sul', 'Parque do Anfiteatro Natural do Lago Sul; horário de acesso publicado pelo Brasília Ambiental.'),
    norm('Parque Ecológico Burle Marx'): ('Plano Piloto', 'Parque ecológico Burle Marx, no Plano Piloto; horário de acesso publicado pelo Brasília Ambiental.'),
}
hour_alias = {
    norm('Parque Ecológico de Águas Claras'): 'PSS-026',
    norm('Parque Distrital das Copaíbas'): 'PSS-083',
    norm('Parque Ecológico Península Sul'): 'PSS-037',
}
for tr in soup('ibram_horarios.html').select('table tr'):
    td = tr.find_all('td')
    if len(td) != 2:
        continue
    name, hours = (clean(x.get_text(' ', strip=True)) for x in td)
    key = norm(name)
    id = hour_alias.get(key) or park_ids.get(key)
    if not id and key in extra_hours:
        ra, desc = extra_hours[key]
        id = add(name)
        update(id, dict(descricao_curta=desc, categoria='Natureza, Ar livre', ambiente='ao_ar_livre',
                        regiao_administrativa=ra, ra_confirmada='nao'), HOURS,
               'Existência e horário confirmados; endereço detalhado e RA ainda requerem confirmação específica.')
        park_ids[key] = id
    if id:
        prior = rows[id]['horarios']
        # A página de organização, atualizada em agosto, é posterior à tabela de julho.
        conflict = id == 'PSS-033' or 'Ezechias' in name
        if conflict:
            update(id, {}, HOURS, f'DIVERGÊNCIA OFICIAL: tabela de horários (06/07/2026): {hours}. Ficha administrativa (agosto/2026): {prior}. Mantida a ficha mais recente; confirmar com a administração.')
        else:
            update(id, {'horarios': hours}, HOURS,
                   'Horários regulares consultados na tabela oficial; conferir interdições e alterações nos canais do parque.')

# Complementação de localização/preço a partir do guia histórico, sem transportar
# seus horários e telefones antigos para o catálogo atual.
guide_records = [
    (24, 'Parque Distrital dos Pequizeiros', 'Planaltina', 'Parque com trilhas de Cerrado e acesso à Cachoeira do Pequizeiro; consultar previamente a gestão.', 'Núcleo Rural Santos Dumont, Planaltina - DF'),
    (28, 'Parque Urbano Bosque do Sudoeste', 'Sudoeste/Octogonal', 'Bosque urbano no Sudoeste com caminhos para lazer ao ar livre.', 'Entre as quadras 4 e 5, Setor Sudoeste - DF'),
    (31, 'Refúgio de Vida Silvestre Canela de Ema', 'Sobradinho II', 'Área protegida com lagoa e vegetação de Cerrado, conhecida como Parque Canela de Ema.', 'Entre as quadras 4 e 5, Sobradinho II - DF'),
    (32, 'Parque Distrital Recanto das Emas', 'Recanto das Emas', 'Área protegida no vale do Ribeirão Monjolo, no Recanto das Emas.', 'Quadra 311, Recanto das Emas - DF'),
]
for page, name, ra, desc, addr in guide_records:
    id = add(name)
    # Endereços serão usados somente após conferência da página pelo pesquisador.
    update(id, dict(descricao_curta=desc, categoria='Natureza, Ar livre', ambiente='ao_ar_livre',
                    regiao_administrativa=ra, ra_confirmada='nao'), f'{GUIDE}#page={page}',
           'REFERÊNCIA HISTÓRICA: guia IBRAM edição 2013/2014. Existência cruzada com listagem oficial consultada em 2026. Horário, preço, contato, endereço de acesso e visitação atual não confirmados; consultar Brasília Ambiental.')
    update(id, {}, LIST)

# Museus físicos: seleção manual, deduplicação por instituição e revisão editorial.
museum_data = json.loads((BASE/'fontes'/'museus_df.json').read_text())['items']
museum_by_id = {x['id']: x for x in museum_data}
# id do cadastro: (id existente ou None, nome normalizado, RA confirmada ou vazio, resumo próprio)
MUSEUMS = {
    1636085: (None, 'Museu da Imprensa', 'Sudoeste/Octogonal', 'Acervo de equipamentos e documentos da história gráfica e da Imprensa Nacional.'),
    1627260: ('PSS-054', None, 'Plano Piloto', None),
    1555449: (None, 'Museu da Educação do Distrito Federal (MUDE)', 'Plano Piloto', 'Instituição dedicada à memória das escolas e da educação no Distrito Federal.'),
    1492677: (None, 'Galeria-Escola A Pilastra', 'Guará', 'Galeria e escola de arte no Guará, com exposições e atividades de formação.'),
    1465596: (None, 'Museu da Polícia Militar do Distrito Federal', '', 'Acervo sobre a trajetória da Polícia Militar e sua participação na história de Brasília.'),
    1446182: ('PSS-135', None, 'Plano Piloto', None),
    1365318: ('PSS-137', None, 'Lago Norte', None),
    1359450: (None, 'Museu do Superior Tribunal de Justiça', 'Plano Piloto', 'Acervo sobre o STJ e o antigo Tribunal Federal de Recursos.'),
    1241095: (None, 'Museu do TCU Ministro Guido Mondin', 'Plano Piloto', 'Museu do Centro Cultural TCU dedicado à memória do Tribunal de Contas da União.'),
    1228171: ('PSS-056', None, 'Sobradinho', None),
    1146164: (None, 'Memorial do TRF1 Desembargador Federal Mauro Leite Soares', 'Plano Piloto', 'Memorial dedicado à história da Justiça Federal da 1ª Região.'),
    1144245: ('PSS-133', None, 'Plano Piloto', None),
    1109344: ('PSS-138', None, 'Jardim Botânico', None),
    928780: ('PSS-132', None, 'Plano Piloto', None),
    793087: (None, 'Museu Correios', 'Plano Piloto', 'Museu sobre a história dos serviços postais e das telecomunicações.'),
    785917: (None, 'Museu de Biologia da Universidade de Brasília', 'Plano Piloto', 'Museu universitário de ciências naturais no Instituto de Ciências Biológicas da UnB.'),
    670882: (None, 'Museu da Inteligência', 'Plano Piloto', 'Museu da ABIN sobre a história e o papel da atividade de inteligência; visitas agendadas.'),
    609636: (None, 'Academia Inclusiva de Autores Brasilienses / Biblioteca Braille Dorina Nowill', 'Taguatinga', 'Espaço de literatura e leitura inclusiva ligado à Biblioteca Braille Dorina Nowill.'),
    554295: (None, 'Museu da Justiça Militar da União', 'Plano Piloto', 'Acervo histórico da Justiça Militar, na sede do Superior Tribunal Militar.'),
    484951: (None, 'Museu Histórico do Senado Federal', 'Plano Piloto', 'Acervo histórico e artístico do Senado Federal, no Palácio do Congresso Nacional.'),
    424106: (None, 'Memorial do Ministério Público Federal', 'Plano Piloto', 'Memorial com recursos interativos sobre a história e a atuação do Ministério Público Federal.'),
    364953: ('PSS-013', None, 'Plano Piloto', None),
    314104: (None, 'Museu do Voto', 'Plano Piloto', 'Museu do Tribunal Superior Eleitoral sobre as eleições e a Justiça Eleitoral.'),
    194538: (None, 'Museu Ministro Sepúlveda Pertence (STF)', 'Plano Piloto', 'Museu dedicado à história do Supremo Tribunal Federal; acesso mediante agendamento.'),
    193018: (None, 'SESI Lab', 'Plano Piloto', 'Museu interativo dedicado a arte, ciência e tecnologia, com atividades educativas.'),
    189070: ('PSS-017', None, '', None),
    169872: (None, 'Museu Nacional do Piano', '', 'Coleção de pianos e pianolas com visitas à Casa do Piano; confirmar agendamento.'),
}
museum_ids = {}
def mv(x, key):
    return clean(x['metadata'].get(key, {}).get('value_as_string', ''))

for mid, (id, name, ra, desc) in MUSEUMS.items():
    x = museum_by_id[mid]
    id = id or add(name)
    museum_ids[mid] = id
    address_parts = [mv(x, k) for k in ['endereco', 'numero-endereco', 'complemento-endereco-2', 'bairro', 'cep-2']]
    address_parts = [p for p in address_parts if p and norm(p) not in ['s n', 'sn']]
    values = dict(endereco=', '.join(address_parts) + ', Brasília - DF', horarios=mv(x, 'dias-e-horarios-de-abertura-para-o-publico'))
    note = 'Cadastro público Visite Museus/Ibram; informações declaradas pela instituição. Horários podem depender da programação institucional.'
    if name:
        values.update(nome=name, descricao_curta=desc, categoria='Cultura', ambiente='coberto', publico='familia, casal, grupo_amigos, sozinho')
    if ra:
        # RA é uma classificação editorial do endereço, separada da comprovação oficial.
        values.update(regiao_administrativa=ra, ra_confirmada='nao')
        note += ' RA classificada a partir do endereço; limites administrativos não verificados.'
    phone = mv(x, 'telefone-para-visitante')
    if phone:
        values['telefone'] = phone
    coords = mv(x, 'geolocalizacao')
    numbers = re.findall(r'-?\d+(?:\.\d+)?', coords)
    # Rejeitar pontos obviamente inválidos e casos de inconsistência conhecidos.
    if len(numbers) == 2 and mid not in [1555449, 1465596, 609636]:
        lat, lon = map(float, numbers)
        if -16.1 < lat < -15.45 and -48.3 < lon < -47.3:
            values.update(latitude=numbers[0], longitude=numbers[1])
            note += ' Coordenadas declaradas no cadastro; sem validação de portaria/entrada.'
    if mid in [1555449, 1465596, 609636]:
        # Não incorporar coordenada errada da fonte em um registro novo.
        note += ' Coordenadas omitidas por inconsistência com o endereço. Confirmar acesso e localização com a instituição.'
    social = x['metadata'].get('redes-sociais', {}).get('value', [])
    handles = []
    if isinstance(social, list):
        for z in social:
            if isinstance(z, dict):
                h = re.search(r'(?:www\.)?instagram.com/([A-Za-z0-9_.]+)', str(z.get('value','')))
                if h and h.group(1) not in ['p','reel','stories']:
                    handles.append('@' + h.group(1))
    if handles:
        values['instagram'] = ', '.join(dict.fromkeys(handles))
    price, policy = mv(x, 'valor-do-ingresso'), mv(x, 'politica-de-gratuidade')
    # Texto "não se aplica" ou valor vazio jamais implica entrada gratuita.
    if re.fullmatch(r'0(?:[.,]00)?', price) or norm(price) in ['gratis', 'gratuito'] or re.search(r'entrada (?:gratuita|franca)|acesso gratuito|museu e gratuito|gratuito para todos', norm(policy)):
        values.update(preco_minimo_brl='R$ 0.00', preco_status='gratuito')
    if policy and norm(policy) != 'nao se aplica':
        values['regras_preco'] = policy
    if mid == 169872:
        values.update(preco_minimo_brl='R$ 40.00', preco_status='pago', regras_preco='Valor de R$ 40 informado no cadastro; escolas públicas com agendamento prévio não pagam. Confirmar condições ao reservar.')
        note += ' RA não confirmada: o bairro declarado e a localização no cadastro exigem revisão.'
    if mid == 1492677:
        note += ' Há cadastro duplicado com coordenada fora do DF; a coordenada foi omitida. Confirmar telefone, pois os cadastros divergem.'
        values.pop('latitude', None); values.pop('longitude', None)
    if mid == 484951:
        note += ' Museu dentro do Congresso: horários do cadastro podem divergir do roteiro de visitação. Confirmar no portal do Congresso; não presumir acesso independente.'
    update(id, values, x['url'], note)

# Outras instituições do cadastro não são automaticamente atrativos turísticos.
selected = set(MUSEUMS)
duplicates = {720952,559102,1134990,948329,491513,490074,318068,164317,149585,272014}
for x in museum_data:
    if x['id'] not in selected and x['id'] not in duplicates:
        candidates.append(dict(nome=x['title'], regiao_administrativa='', fonte_url=x['url'],
                               motivo='Excluído da seleção principal: instituição virtual, endereço físico/visitação insuficientes, ou cadastro sem perfil de atrativo turístico.',
                               dados_localizados='Endereço: ' + mv(x, 'endereco') + '; horários: ' + mv(x, 'dias-e-horarios-de-abertura-para-o-publico')))

# Complementos e correções com as páginas do operador, em complementos.json.
for item in json.loads((BASE/'complementos.json').read_text()):
    id = item.get('id') or museum_ids.get(item.get('museu_id'))
    if not id:
        id = add(item['nome'])
    update(id, item['campos'], item['url'], item.get('observacao', ''), item.get('fontes_por_campo'))
    for url in item.get('fontes_adicionais', []):
        update(id, {}, url)

# Pontos oficiais de sedes administrativas: não representam necessariamente a
# portaria ou o início da trilha. Seleção explícita por objectid, sem geocodificação.
GIS = 'https://onda.ibram.df.gov.br/server/rest/services/IDE_Brasilia_Ambiental/Espacos_Territoriais_Especialmente_Protegidos_ETEPs/MapServer/2'
gis_matches = {
    4:'PSS-139', 5:'PSS-143', 6:'PSS-152', 7:'PSS-144', 8:'PSS-082',
    9:'PSS-023', 10:'PSS-141', 11:'PSS-026', 13:'PSS-150', 17:'PSS-151',
    19:'PSS-157',20:'PSS-033',21:'PSS-147',22:'PSS-145',23:'PSS-142',26:'PSS-148',27:'PSS-155',
}
for feature in json.loads((BASE/'fontes'/'ibram_sedes.json').read_text()).get('features', []):
    oid = feature['attributes']['objectid']
    if oid in gis_matches:
        update(gis_matches[oid], dict(latitude=str(feature['geometry']['y']), longitude=str(feature['geometry']['x'])),
               GIS + '/' + str(oid), 'Coordenadas da SEDE ADMINISTRATIVA na camada pública do Brasília Ambiental (WGS84), não necessariamente da entrada de visitantes. Fonte cartográfica sem data de atualização explícita.')

# Filas de pesquisa: a listagem comprova existência, não entrada livre ou visitação.
present_names = {norm(r['nome']) for r in rows.values()}
list_article = soup('ibram_listagem.html').select_one('.journal-content-article')
if list_article:
    for p in list_article.find_all(['p']):
        n = clean(p.get_text(' ', strip=True))
        if not n or len(n) > 160 or not re.match(r'^(PARQUE|REFÚGIO|ESTAÇÃO|MONUMENTO|RESERVA|FLORESTA)', n):
            continue
        if any(norm(n) == key for key in present_names):
            continue
        # Equivalências de nomes e atrativos já presentes.
        aliases = ['olhos', 'aguas claras', 'dombosco', 'dom bosco', 'peninsula', 'copaibas', 'garcas', 'aguas emendadas',
                   'gama prainha', 'jequitiba', 'tororo', 'lago norte', 'sucupira', 'canela de ema',
                   'recanto das emas', 'pequizeir', 'areal', 'saburo', 'cortado', 'asa sul', 'bernardo', 'veredinha', 'tres meninas', 'paranoa']
        if any(a in norm(n) for a in aliases):
            continue
        candidates.append(dict(nome=n.title(), regiao_administrativa='', fonte_url=LIST,
             motivo='Unidade listada oficialmente. Visitação atual, implantação, acesso e eventual equivalência com outras unidades ainda não confirmados; não tratar como parque aberto.', dados_localizados='Nome e existência na listagem de unidades de conservação.'))

# Entradas repetidas na fila não aumentam artificialmente a cobertura.
candidates = list({norm(c['nome']):c for c in candidates}.values())
for c in candidates:
    if norm(c['nome']) == norm('Parque Ecológico e Vivencial de Sobradinho'):
        c['motivo'] = 'Antiga unidade incorporada ao Parque Ecológico dos Jequitibás, conforme ficha administrativa de 2026. Não criar passeio duplicado.'
        c['fonte_url'] = ORG

# Equipamentos permanentes podem sediar eventos, mas esta entrega não usa o
# marcador de eventos como categoria de passeio.
for id, r in rows.items():
    cats = [x.strip() for x in r['categoria'].split(',')]
    if 'Eventos' in cats:
        r['categoria'] = ', '.join(x for x in cats if x != 'Eventos')
        log(id, 'categoria', r['categoria'], 'origem.csv',
            'Removido marcador Eventos do equipamento permanente para atender ao recorte solicitado; nome e demais categorias preservados.', 'normalizacao_editorial_de_escopo')

# Auditoria explicita também cada campo herdado para evitar falsa validação integral.
confirmed = {(e['id_passeio'], e['campo']) for e in evidence}
orig_by_id = {r['id_passeio']:r for r in original}
for id, r in rows.items():
    if id in orig_by_id:
        for field in COLS:
            if field in ['id_passeio','status_verificacao','data_verificacao','verificacao_horario_preco','fonte_url']:
                continue
            if (id, field) not in confirmed and r[field]:
                evidence.append(dict(id_passeio=id, nome=r['nome'], campo=field, valor=r[field],
                    fonte_url=orig_by_id[id]['fonte_url'], data_consulta='', metodo='herdado_nao_revalidado',
                    observacao='Valor preservado do arquivo fornecido. A URL e as marcações de verificação da origem não comprovam nova checagem.'))

result = list(rows.values())
new = [rows[id] for id in new_ids]
revised = [r for r in result if r['id_passeio'] in reviewed and r['id_passeio'] not in new_ids]

def write_csv(name, data, fields):
    with (BASE/name).open('w', encoding='utf-8-sig', newline='') as f:
        w=csv.DictWriter(f, fieldnames=fields);w.writeheader();w.writerows(data)

write_csv('catalogo_locais_fixos.csv', result, COLS)
write_csv('somente_novos_locais.csv', new, COLS)
write_csv('locais_revisados.csv', revised, COLS)
write_csv('evidencias.csv', evidence, list(evidence[0]))
write_csv('fora_do_catalogo.csv', excluded, list(excluded[0]))
write_csv('candidatos_a_confirmar.csv', candidates, list(candidates[0]))

stats = dict(originais=len(original), removidos=len(excluded), novos=len(new), revisados=len(revised),
             total=len(result), herdados_sem_nova_consulta=len(result)-len(reviewed), candidatos=len(candidates),
             regioes=Counter(r['regiao_administrativa'] or 'Não confirmada' for r in result),
             campos_com_evidencia=len({(e['id_passeio'],e['campo']) for e in evidence if e['metodo']=='consulta_fonte_publica'}))
(BASE/'resumo.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2)+'\n')

wb=Workbook();wb.remove(wb.active)
instructions=[
    ['Item','Orientação'],
    ['Escopo','Lugares fixos do Distrito Federal. Não inclui eventos, festas, shows, feiras sazonais ou exposições temporárias como registros próprios.'],
    ['Data da pesquisa', DATA],
    ['Total de locais',len(result)],['Novos locais',len(new)],['Registros originais revisados',len(revised)],
    ['Origem','Arquivo fornecido com 138 registros e 24 colunas, preservado integralmente na aba Origem e em origem.csv.'],
    ['Catálogo','As mesmas 24 colunas da planilha original, na mesma ordem. IDs anteriores preservados; novos IDs a partir de PSS-139.'],
    ['parcial','Ao menos parte dos campos consultada em fonte pública. Não significa que todos os dados da linha foram validados. Confira Evidencias.'],
    ['pendente','Registro herdado, sem nova consulta. Data de verificação fica vazia nesta versão.'],
    ['Vazios','Informação não localizada ou não confirmada. Nunca equivalem a zero, ausência de acessibilidade ou inadequação para crianças.'],
    ['Preços','Nos campos pesquisados, preço de referência da entrada regular/inteira adulta, mantendo a convenção do arquivo original; não é o menor valor entre descontos, gratuidades ou dias promocionais. Consulte regras_preco. Preço desconhecido fica vazio.'],
    ['Datas','data_verificacao registra consulta nesta pesquisa. Não garante que o conteúdo consultado foi atualizado naquela data.'],
    ['Coordenadas','Somente coordenadas fornecidas pelas fontes; não geocodificadas ou inventadas. Cadastros com inconsistências conhecidas foram omitidos.'],
    ['Adequação infantil','Classificação editorial a partir de equipamento infantil ou proposta educativa explícita; não é certificação de segurança.'],
    ['RA','ra_confirmada=nao quando a região é classificação editorial do endereço, sem conferência específica de limites administrativos.'],
    ['Horários conflitantes','Divergências constam de verificacao_horario_preco. Preferida a ficha mais recente quando a data da atualização é identificável.'],
    ['Campos herdados','Evidencias distingue consulta_fonte_publica, normalizacao_editorial_de_escopo e herdado_nao_revalidado. A aba Origem preserva os valores anteriores.'],
    ['Fora do catálogo','Eixão do Lazer foi removido por ser atividade recorrente; os demais candidatos requerem confirmação de visitação ou endereço.'],
    ['Guia histórico','Guia do IBRAM edição 2013/2014 usado para existência/descrição; seus preços, telefones e horários antigos não foram adotados como atuais.'],
    ['Importação','CSV de pesquisa, não importado no Supabase e sem alteração do catálogo usado pelo site. Os valores de status devem ser mapeados ao esquema do importador.'],
    ['Cobertura','Levantamento de fontes disponíveis; não representa todos os locais existentes no DF.'],
]
def sheet(name, data, fields=None):
    ws=wb.create_sheet(name)
    if fields:
        ws.append(fields)
        for r in data:ws.append([r.get(k,'') for k in fields])
    else:
        for r in data:ws.append(r)
    ws.freeze_panes='C2' if fields==COLS else 'A2'
    ws.sheet_view.showGridLines=False
    ws.row_dimensions[1].height=32
    for c in ws[1]:
        c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='174D42');c.alignment=Alignment(wrap_text=True,vertical='center')
    for i, column in enumerate(ws.columns, 1):
        key=ws.cell(1,i).value
        width=54 if key in ['descricao_curta','endereco','horarios','acessibilidade','regras_preco','fonte_url','observacao','motivo','dados_localizados','valor','Orientação','verificacao_horario_preco'] else 32 if key=='nome' else 22
        ws.column_dimensions[get_column_letter(i)].width=width
        for c in list(column)[1:]:
            # Tratar todos os dados externos como texto, nunca como fórmulas.
            if isinstance(c.value,str):c.data_type='s'
            c.alignment=Alignment(wrap_text=True,vertical='top')
            if key=='fonte_url' and isinstance(c.value,str) and c.value.startswith('https://') and ' | ' not in c.value:
                c.hyperlink=c.value
                c.font=Font(color='1765A3',underline='single')
    for i in range(2,ws.max_row+1):ws.row_dimensions[i].height=62
    if ws.max_row>1:
        t=Table(displayName='Tabela'+str(len(wb.worksheets)),ref=ws.dimensions)
        t.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True)
        ws.add_table(t)
    return ws

sheet('Leia-me', instructions)
sheet('Catalogo',result,COLS)
sheet('Novos locais',new,COLS)
sheet('Locais revisados',revised,COLS)
sheet('Evidencias',evidence,list(evidence[0]))
sheet('Candidatos a confirmar',candidates,list(candidates[0]))
sheet('Fora do catalogo',excluded,list(excluded[0]))
sheet('Origem',original,COLS)
sheet('Cobertura por RA',[['Região administrativa','Quantidade']]+list(stats['regioes'].items()))
outfile=BASE/'catalogo_locais_fixos.xlsx'
wb.save(outfile)

# Verificações de integridade dos artefatos entregues.
assert len({r['id_passeio'] for r in result})==len(result)
assert len({norm(r['nome']) for r in new})==len(new)
assert len(result)==len(original)-len(excluded)+len(new)
assert all(list(r)==COLS for r in result)
assert not any(r['id_passeio']=='PSS-020' for r in result)
for r in new:
    assert r['fonte_url'] and r['nome'] and r['descricao_curta']
    assert r['status_verificacao']=='parcial'
    if r['latitude'] or r['longitude']:
        assert r['latitude'] and r['longitude']
        assert -16.1<float(r['latitude'])<-15.45 and -48.3<float(r['longitude'])<-47.3
    if r['preco_minimo_brl']:
        assert re.fullmatch(r'R\$ \d+\.\d{2}',r['preco_minimo_brl'])
for filename, expected in [('catalogo_locais_fixos.csv',result),('somente_novos_locais.csv',new)]:
    with (BASE/filename).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f);assert reader.fieldnames==COLS;assert list(reader)==expected
check=load_workbook(outfile,read_only=True,data_only=False)
assert check['Catalogo'].max_row==len(result)+1
assert list(next(check['Catalogo'].values))==COLS
assert all(c.data_type!='f' for ws in check for row in ws for c in row)
check.close()
print(json.dumps(stats,ensure_ascii=False,indent=2))
