import sqlite3
from pathlib import Path
from typing import Any, Iterable

DB_PATH = Path(__file__).resolve().parent / "pragas_soja.db"

# IDs devem permanecer idênticos aos IDs das classes definidos no data.yaml do YOLO (0 a 11).
# Campos: (id, nome_cientifico, especie_base, nome_popular, tipo, status_praga,
#          grupo_funcional, nivel_acao, dano_principal, recomendacao_individual)
ESPECIES = [
    (
        0,
        "Anticarsia_gemmatalis",
        "Anticarsia_gemmatalis",
        "Lagarta-da-soja",
        "PRAGA",
        "Primária (desfolhadora)",
        "Lagarta desfolhadora",
        "20 lagartas (>1,5 cm)/m linear (40/pano-de-batida de 2 m) ou 30% de desfolha (vegetativo) / 15% (reprodutivo).",
        "Desfolha intensa, reduzindo drasticamente a área fotossintética; em surtos severos pode atacar pecíolos e vagens.",
        "Monitorar com pano-de-batida. Em lagartas pequenas (<1,5 cm), priorizar Baculovirus anticarsia (AgMNPV) ou Bt (kurstaki/aizawai); em pressões maiores ou mistas, usar diamidas (IRAC 28) ou diacilhidrazinas (IRAC 18) seletivas.",
    ),
    (
        1,
        "Coccinellidae",
        "Coccinellidae",
        "Joaninha (Inimigo Natural)",
        "INIMIGO_NATURAL",
        "Agente de controle biológico",
        "Predador benéfico",
        "NÃO PULVERIZAR — Agente de controle biológico conservativo (ex.: Cycloneda sanguinea, Eriopis connexa, Harmonia axyridis).",
        "Nenhum dano à cultura; adultos e larvas predam pulgões, mosca-branca, ovos e lagartas recém-eclodidas de pragas.",
        "Preservar na área. Se coexistirem pragas acima do nível de ação, priorizar biológicos ou inseticidas seletivos Classe 1 IOBC e evitar piretroides, organofosforados e misturas de amplo espectro.",
    ),
    (
        2,
        "Diabrotica_speciosa",
        "Diabrotica_speciosa",
        "Vaquinha / Patriota",
        "PRAGA",
        "Secundária (desfolhadora/solo)",
        "Coleóptero desfolhador",
        "30% de desfolha (vegetativo) ou 15% (reprodutivo); atenção redobrada em plântulas (cotilédones/V1-V2) e soja após milho.",
        "Adultos causam perfurações rendilhadas em folhas, brotos e flores; larvas (larva-alfinete) atacam raízes e nódulos no solo.",
        "Monitorar bordaduras e desfolha conjunta. Priorizar rotação de culturas, eliminação de tigueras e Beauveria bassiana (registrado no Brasil); usar químico foliar localizado apenas se atingir nível de desfolha.",
    ),
    (
        3,
        "Edessa_meditabunda",
        "Edessa_meditabunda",
        "Percevejo-asa-preta",
        "PRAGA",
        "Secundária (complexo de percevejos)",
        "Percevejo sugador",
        "Entra na soma do complexo de percevejos a partir de R3: 2 percevejos (>=0,5 cm)/m linear (grãos) ou 1/m (sementes) no pano-de-batida.",
        "Suga preferencialmente hastes/caules e também vagens; causa lesões escuras e retenção foliar, com menor dano direto às sementes que E. heros e N. viridula.",
        "Nunca aplicar antes de R3. Contabilizar junto ao complexo no pano-de-batida; preservar parasitoides de ovos (Telenomus podisi / Trissolcus urichi) e rotacionar modos de ação apenas acima do NA.",
    ),
    (
        4,
        "Euschistus_heros_adulto",
        "Euschistus_heros",
        "Percevejo-marrom (Adulto)",
        "PRAGA",
        "Primária (praga-chave)",
        "Percevejo sugador",
        "A partir de R3: 2 percevejos (>=0,5 cm)/m linear (grãos) ou 1/m (sementes) no pano-de-batida (somando adultos + ninfas de 3º-5º ínstar).",
        "Sucção direta de vagens e grãos, provocando chochamento, enrugamento, queda de peso/germinação e retenção foliar ('soja louca').",
        "Não fazer controle preventivo antes de R3. Na colonização/postura (R1-R2), liberar Telenomus podisi nas bordaduras; acima do NA em R3-R6, rotacionar modos de ação (IRAC 4A, 3A, 1B, 4C) devido à resistência.",
    ),
    (
        5,
        "Euschistus_heros_ninfa",
        "Euschistus_heros",
        "Percevejo-marrom (Ninfa)",
        "PRAGA",
        "Primária (praga-chave)",
        "Percevejo sugador",
        "Contabilizar ninfas >=0,5 cm (3º ao 5º ínstar) na soma de 2 percevejos/m (grãos) ou 1/m (sementes) a partir de R3.",
        "Indica reprodução ativa na lavoura; a partir do 3º ínstar causa dano econômico severo às vagens e grãos.",
        "Ninfas são mais suscetíveis a fungos (Metarhizium anisopliae / Beauveria bassiana) e ao controle do complexo acima do NA em R3+. Atenção: Telenomus podisi atua apenas sobre ovos (próxima geração), não sobre ninfas já eclodidas.",
    ),
    (
        6,
        "Gastropoda",
        "Gastropoda",
        "Lesmas e Caramujos",
        "PRAGA",
        "Secundária (plantio direto úmido)",
        "Molusco",
        "Monitoramento noturno em reboleiras úmidas: agir ao constatar corte de plântulas ou desfolha inicial severa comprometendo o estande.",
        "Raspagem de folhas, cotilédones e corte de plântulas recém-emergidas, sobretudo sob palhada densa e alta umidade.",
        "Inseticidas convencionais não controlam moluscos e o metaldeído é PROIBIDO para uso agrícola no Brasil (apenas domissanitário). Usar iscas granuladas de fosfato férrico registradas no MAPA/Agrofit (conferir cultura na bula) e manejo/esmagamento mecânico na palhada.",
    ),
    (
        7,
        "Lagria_villosa",
        "Lagria_villosa",
        "Bicho-capixaba / Idiamim",
        "PRAGA",
        "Secundária / Esporádica (oportunista)",
        "Coleóptero secundário",
        "Sem nível de ação específico na soja; considerar apenas na desfolha total conjunta (30% vegetativo / 15% reprodutivo).",
        "Papel ecológico misto: larvas são detritívoras na palhada e adultos raspam/perfuram folhas e flores, raramente atingindo dano econômico na soja.",
        "Sem recomendação de controle químico isolado nas diretrizes MIP de soja (consultar Agrofit em surtos atípicos). Evitar pulverizações isoladas; adotar rotação de culturas, manejo de palhada e conservação de inimigos naturais.",
    ),
    (
        8,
        "Nezara_viridula_adulto",
        "Nezara_viridula",
        "Percevejo-verde (Adulto)",
        "PRAGA",
        "Primária (praga-chave)",
        "Percevejo sugador",
        "A partir de R3: 2 percevejos (>=0,5 cm)/m linear (grãos) ou 1/m (sementes) na soma do complexo no pano-de-batida.",
        "Sucção de vagens/grãos, chochamento, retenção foliar e transmissão do fungo Nematospora coryli (mancha-de-levedura).",
        "Integrar ao manejo do complexo de percevejos a partir de R3. Preservar o parasitoide preferencial Trissolcus basalis (Telenomus podisi apresenta baixo parasitismo em N. viridula).",
    ),
    (
        9,
        "Nezara_viridula_ninfa",
        "Nezara_viridula",
        "Percevejo-verde (Ninfa)",
        "PRAGA",
        "Primária (praga-chave)",
        "Percevejo sugador",
        "Contabilizar ninfas >=0,5 cm (3º ao 5º ínstar) na soma de 2 percevejos/m (grãos) ou 1/m (sementes) a partir de R3.",
        "Ninfas gregárias nos primeiros ínstares e altamente danosas às vagens e sementes a partir do 3º ínstar.",
        "Intervir ao atingir NA a partir de R3; ninfas apresentam maior suscetibilidade a fungos entomopatogênicos (M. anisopliae / B. bassiana) e ao controle integrado do complexo (parasitoides de ovos não eliminam ninfas já eclodidas).",
    ),
    (
        10,
        "Rhammatocerus_schistocercoides",
        "Rhammatocerus_schistocercoides",
        "Gafanhoto-do-Mato-Grosso",
        "PRAGA",
        "Esporádica / Regional (surtos)",
        "Ortóptero desfolhador",
        "Monitorar áreas de postura/eclosão e bordaduras; intervir preventivamente sobre bandas de ninfas ou ao atingir 30% (veg.) / 15% (rep.) de desfolha.",
        "Corte rápido e severo de folhas, pecíolos e ponteiros quando forma bandas de ninfas ou nuvens de adultos.",
        "Priorizar controle biológico específico com Metarhizium acridum sobre bandas de ninfas (antes do voo). Em surtos químicos, conferir registro vigente na bula para soja no Agrofit e priorizar aplicações localizadas em bordaduras/bandas.",
    ),
    (
        11,
        "Spodoptera_albula",
        "Spodoptera_albula",
        "Lagarta-spodoptera (Complexo Spodoptera)",
        "PRAGA",
        "Primária/Esporádica (complexo Spodoptera)",
        "Lagarta desfolhadora/vagens",
        "Vegetativo: 20 lagartas/m ou 30% desfolha. Reprodutivo: 10 lagartas/m, 15% desfolha ou 10% de vagens atacadas.",
        "Consome grande área foliar e perfura vagens/grãos em formação. ATENÇÃO: soja transgênica Bt (Cry1Ac) NÃO controla o gênero Spodoptera.",
        "Baculovirus anticarsia (AgMNPV) NÃO controla S. albula. Em lagartas pequenas (1º-2º ínstar), usar Bt aizawai ou Metarhizium rileyi; em pressões maiores ou ataque a vagens, usar diamidas (IRAC 28), metoxifenozida (IRAC 18) ou espinosinas (IRAC 5).",
    ),
]

# Estratégias MIP auditadas com base na Embrapa Soja, IRAC-BR, MAPA/Agrofit e protocolo IOBC.
# Campos: (id, nome, categoria, grupo_irac, seletivo_inimigos_naturais,
#          classe_iobc_coccinellidae, momento_aplicacao, descricao)
ESTRATEGIAS_MIP = [
    (
        1,
        "Baculovirus anticarsia (AgMNPV)",
        "Controle Biológico",
        "Biológico (Vírus)",
        1,
        "Classe 1 (Inócuo)",
        "Lagartas pequenas (<1,5 cm), fim da tarde ou dias nublados (sensível à radiação UV).",
        "Estritamente específico para Anticarsia gemmatalis (sem efeito em Spodoptera albula). Age por ingestão (morte em 5-7 dias) com preservação total de Coccinellidae.",
    ),
    (
        2,
        "Bacillus thuringiensis (Bt aizawai / Bt kurstaki)",
        "Controle Biológico",
        "Biológico (IRAC 11A)",
        1,
        "Classe 1 (Inócuo)",
        "Lagartas pequenas (1º ao 3º ínstar), boa cobertura foliar e aplicação no fim da tarde.",
        "Altamente seletivo a inimigos naturais. Para Anticarsia gemmatalis, Bt kurstaki e Bt aizawai são eficazes; havendo Spodoptera albula, priorizar formulações de Bt aizawai sobre lagartas neonatas/2º ínstar.",
    ),
    (
        3,
        "Fungo Entomopatogênico Metarhizium rileyi (Doença-branca)",
        "Controle Biológico",
        "Biológico (Fungo)",
        1,
        "Classe 1 (Inócuo)",
        "Ínstares iniciais das lagartas, sob boa umidade relativa; evitar mistura com fungicidas incompatíveis.",
        "Fungo específico de lepidópteros-praga (Anticarsia e Spodoptera), com 4 marcas comerciais registradas no Agrofit (ex.: Dissara, Epizotil, Nomu-Protec, Spodomax — conferir alvo na bula) e excelente seletividade a joaninhas.",
    ),
    (
        4,
        "Parasitoide de Ovos de Lepidópteros (Trichogramma pretiosum)",
        "Controle Biológico",
        "Biológico (Parasitoide)",
        1,
        "Classe 1 (Inócuo)",
        "Liberação inundativa no início das posturas/voo de mariposas (atua exclusivamente sobre ovos).",
        "Registrado comercialmente no Brasil e responsável por >90% do parasitismo natural de ovos de lagartas na soja; compatível com Coccinellidae (Telenomus remus ainda não possui registro comercial no Brasil).",
    ),
    (
        5,
        "Diamidas (IRAC 28) ou Diacilhidrazinas (IRAC 18) — Químico Seletivo para Lagartas",
        "Controle Químico Seletivo",
        "IRAC 28 / IRAC 18",
        1,
        "Classe 1 (Inócuo)",
        "Ao atingir NA (20 lagartas/m veg.; 10/m para Spodoptera em reprodutivo ou 10% vagens atacadas).",
        "Clorantraniliprole (>80% de eficiência relatada sobre A. gemmatalis e complexo Spodoptera), flubendiamida (IRAC 28) e metoxifenozida (IRAC 18) oferecem alto controle preservando ovos, larvas e adultos de Coccinellidae.",
    ),
    (
        6,
        "Espinosinas (IRAC 5: Espinetoram / Espinosade) para Lagartas",
        "Controle Químico (Seletividade Moderada)",
        "IRAC 5",
        0,
        "Classe 2-3 (Cautela em larvas/parasitoides)",
        "Rotação de modos de ação contra Spodoptera albula e lagartas desfolhadoras acima do NA.",
        "Alta eficiência sobre complexo Spodoptera e A. gemmatalis, mas pode causar efeitos subletais ou moderadamente nocivos (Classe 2-3 IOBC) a larvas de predadores e parasitoides; priorizar IRAC 28/18 ou biológicos se houver joaninhas.",
    ),
    (
        7,
        "Benzoilureias / Inibidores da Síntese de Quitina (IRAC 15: Diflubenzurom / Novalurom / Lufenurom)",
        "Controle Químico (Seletividade Parcial)",
        "IRAC 15",
        0,
        "Classe 2-3 (Nocivo a ovos/larvas de joaninhas; inócuo a adultos)",
        "Sobre lagartas pequenas (<1,5 cm) ou ninfas de gafanhoto (conferir registro vigente para a cultura na bula Agrofit).",
        "Eficazes em lagartas jovens e ninfas de gafanhotos (IRAC 15 concentra os 9 registros no Agrofit para R. schistocercoides em trigo; verificar bula para soja), porém estudos IOBC mostram efeitos letais/subletais sobre ovos e larvas de Coccinellidae.",
    ),
    (
        8,
        "Parasitoide de Ovos Telenomus podisi (Liberação Aplicada)",
        "Controle Biológico",
        "Biológico (Parasitoide)",
        1,
        "Classe 1 (Inócuo)",
        "Preventivo na chegada de adultos/início das posturas (final do vegetativo / R1-R2), iniciando nas bordaduras (atua exclusivamente em ovos).",
        "Registrado comercialmente no Brasil (ex.: Biopodisi, Podisibug, Defender). Forte preferência por ovos de Euschistus heros (>80% parasitismo) e atua sobre Edessa meditabunda; baixo parasitismo em Nezara viridula e sem ação direta sobre ninfas.",
    ),
    (
        9,
        "Conservação do Parasitoide de Ovos Trissolcus basalis",
        "Controle Biológico",
        "Biológico (Parasitoide)",
        1,
        "Classe 1 (Inócuo)",
        "Preservação contínua na chegada de adultos/posturas desde R1-R2; evitar pulverizações neurotóxicas de amplo espectro.",
        "Principal parasitoide natural de ovos de Nezara viridula (>90% do parasitismo natural na espécie); atua sobre novas posturas sem impacto em Coccinellidae.",
    ),
    (
        10,
        "Fungos Entomopatogênicos Beauveria bassiana e Metarhizium anisopliae",
        "Controle Biológico",
        "Biológico (Fungo)",
        1,
        "Classe 1-2 (Baixo impacto em campo)",
        "Aplicar no fim da tarde sob boa umidade sobre ninfas e adultos; evitar mistura com fungicidas tóxicos.",
        "M. anisopliae e B. bassiana possuem isolados comerciais registrados para percevejos (alta mortalidade em ninfas e controle de adultos de E. heros e complexo) e B. bassiana tem produtos registrados no Brasil para Diabrotica speciosa.",
    ),
    (
        11,
        "Controle Químico do Complexo de Percevejos (Rotação IRAC 4A, 3A, 1B, 4C)",
        "Controle Químico Convencional",
        "IRAC 4A+3A / 1B / 4C / 4A",
        0,
        "Classe 3-4 (Nocivo)",
        "SOMENTE a partir de R3 ao atingir 2 percevejos/m (grãos) ou 1/m (sementes); nunca aplicar preventivamente.",
        "Misturas de neonicotinoides + piretroides, organofosforados (acefato), sulfoxaflor ou dinotefuram controlam o complexo (E. heros, N. viridula, E. meditabunda), mas piretroides/organofosforados/misturas são altamente nocivos a Coccinellidae e T. podisi. Rotacionar MoA devido à resistência de E. heros.",
    ),
    (
        12,
        "Fungo Específico Metarhizium acridum (Acrididae)",
        "Controle Biológico",
        "Biológico (Fungo específico)",
        1,
        "Classe 1 (Inócuo)",
        "Aplicação preventiva sobre bandas de ninfas de gafanhotos (antes da fase alada), em óleo/UBV.",
        "Estritamente específico para gafanhotos (Rhammatocerus schistocercoides — isolado Embrapa CG 423); tolerante a altas temperaturas e seguro para Coccinellidae, abelhas e vertebrados. Não controla percevejos ou coleópteros; conferir disponibilidade/registro vigente.",
    ),
    (
        13,
        "Controle Químico Localizado de Coleópteros/Ortópteros em Bordadura",
        "Controle Químico Convencional",
        "IRAC 3A / 4A / 1B",
        0,
        "Classe 3-4 (Nocivo)",
        "Apenas acima de 30% (veg.) / 15% (rep.) de desfolha ou nuvens em bordaduras, seguindo bula Agrofit.",
        "Aplicação dirigida em faixas/bordaduras (seletividade ecológica) para adultos de Diabrotica speciosa (ou tratamento de sementes com tiametoxam em histórico severo) e surtos severos de R. schistocercoides conforme registro. Evitar em área total com Coccinellidae.",
    ),
    (
        14,
        "Iscas Granuladas de Fosfato Férrico (FePO4) + Manejo Cultural de Palhada",
        "Controle Específico / Cultural",
        "Moluscicida Inorgânico + Cultural",
        1,
        "Classe 1 (Inócuo)",
        "Início da infestação em reboleiras úmidas/horário noturno; esmagamento mecânico na palhada antes do plantio.",
        "Único moluscicida legalizado no MAPA/Agrofit para uso agrícola (ex.: Ironmax Pro registrado para 'Todas as culturas'; conferir cultura na bula de cada marca; metaldeído é proibido em lavouras). Específico para Gastropoda e atóxico a Coccinellidae; associar manejo de palhada (~40% controle mecânico de caracóis).",
    ),
    (
        15,
        "Manejo Cultural e Monitoramento de Desfolha Conjunta (Sem Pulverização Isolada)",
        "Controle Cultural / MIP",
        "Cultural / Monitoramento",
        1,
        "Classe 1 (Inócuo)",
        "Contínuo (rotação de culturas, manejo de palhada/tigueras e avaliação semanal de desfolha).",
        "Conduta principal para Lagria villosa (praga secundária sem recomendação de controle químico isolado em soja) e complementar essencial para Diabrotica speciosa (eliminação de tigueras de milho e hospedeiros). Preserva 100% dos inimigos naturais.",
    ),
]

# Mapeamento rigoroso (especie_id, estrategia_id) validado biologicamente:
# - ID 1 (Coccinellidae) não recebe estratégias de controle.
# - Parasitoides de ovos (8 e 9) vinculados apenas às fases adultas (oviposição).
# - AgMNPV (1) exclusivo para A. gemmatalis; M. acridum (12) exclusivo para R. schistocercoides.
ESPECIE_ESTRATEGIA = [
    # 0: Anticarsia_gemmatalis
    (0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0, 6), (0, 7),
    # 1: Coccinellidae -> preservado (sem controle)
    # 2: Diabrotica_speciosa
    (2, 10), (2, 13), (2, 15),
    # 3: Edessa_meditabunda
    (3, 8), (3, 10), (3, 11),
    # 4: Euschistus_heros_adulto
    (4, 8), (4, 10), (4, 11),
    # 5: Euschistus_heros_ninfa
    (5, 10), (5, 11),
    # 6: Gastropoda
    (6, 14),
    # 7: Lagria_villosa
    (7, 15),
    # 8: Nezara_viridula_adulto
    (8, 9), (8, 10), (8, 11),
    # 9: Nezara_viridula_ninfa
    (9, 10), (9, 11),
    # 10: Rhammatocerus_schistocercoides
    (10, 12), (10, 7), (10, 13),
    # 11: Spodoptera_albula
    (11, 2), (11, 3), (11, 4), (11, 5), (11, 6), (11, 7),
]


def criar_e_popular_banco(db_path: Path = DB_PATH) -> None:
    """Cria as tabelas do banco SQLite com integridade referencial e popula a base MIP."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    cur.executescript(
        """
        DROP TABLE IF EXISTS especie_estrategia;
        DROP TABLE IF EXISTS estrategias_mip;
        DROP TABLE IF EXISTS especies;

        CREATE TABLE especies (
            id INTEGER PRIMARY KEY,
            nome_cientifico TEXT NOT NULL,
            especie_base TEXT NOT NULL,
            nome_popular TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK (tipo IN ('PRAGA', 'INIMIGO_NATURAL')),
            status_praga TEXT NOT NULL,
            grupo_funcional TEXT NOT NULL,
            nivel_acao TEXT NOT NULL,
            dano_principal TEXT NOT NULL,
            recomendacao_individual TEXT NOT NULL
        );

        CREATE TABLE estrategias_mip (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            categoria TEXT NOT NULL,
            grupo_irac TEXT NOT NULL,
            seletivo_inimigos_naturais INTEGER NOT NULL CHECK (seletivo_inimigos_naturais IN (0, 1)),
            classe_iobc_coccinellidae TEXT NOT NULL,
            momento_aplicacao TEXT NOT NULL,
            descricao TEXT NOT NULL
        );

        CREATE TABLE especie_estrategia (
            especie_id INTEGER NOT NULL,
            estrategia_id INTEGER NOT NULL,
            PRIMARY KEY (especie_id, estrategia_id),
            FOREIGN KEY (especie_id) REFERENCES especies(id),
            FOREIGN KEY (estrategia_id) REFERENCES estrategias_mip(id)
        );
        """
    )

    cur.executemany(
        """
        INSERT INTO especies (
            id, nome_cientifico, especie_base, nome_popular, tipo, status_praga,
            grupo_funcional, nivel_acao, dano_principal, recomendacao_individual
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ESPECIES,
    )

    cur.executemany(
        """
        INSERT INTO estrategias_mip (
            id, nome, categoria, grupo_irac, seletivo_inimigos_naturais,
            classe_iobc_coccinellidae, momento_aplicacao, descricao
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ESTRATEGIAS_MIP,
    )

    cur.executemany(
        "INSERT INTO especie_estrategia (especie_id, estrategia_id) VALUES (?, ?)",
        ESPECIE_ESTRATEGIA,
    )

    conn.commit()
    conn.close()


def _montar_plano_combinado(
    praga_ids: set[int],
    especie_por_id: dict[int, str],
    estrategias: list[dict[str, Any]],
    priorizar_seletivos: bool,
) -> list[dict[str, Any]]:
    """Seleciona o menor conjunto de estratégias para cobrir 100% das pragas detectadas."""
    pendentes = set(praga_ids)
    plano = []
    candidatas = list(estrategias)

    while pendentes:
        melhor = None
        melhor_score = (-1, -1, -1, -1)

        for est in candidatas:
            novas_cobertas = pendentes & est["ids_atendidos_set"]
            if not novas_cobertas:
                continue

            novas_especies = {especie_por_id[cid] for cid in novas_cobertas}
            seletivo_score = int(est["seletivo"]) if priorizar_seletivos else 0
            # Prioriza seletividade quando há inimigo natural, depois maior cobertura
            # de espécies únicas, depois classes YOLO e seletividade como desempate geral.
            score = (
                seletivo_score,
                len(novas_especies),
                len(novas_cobertas),
                int(est["seletivo"]),
            )
            if score > melhor_score:
                melhor_score = score
                melhor = (est, novas_cobertas)

        if not melhor:
            break

        est_escolhida, cobertas = melhor
        plano.append(
            {
                "estrategia_id": est_escolhida["estrategia_id"],
                "estrategia": est_escolhida["estrategia"],
                "categoria": est_escolhida["categoria"],
                "grupo_irac": est_escolhida["grupo_irac"],
                "seletivo": est_escolhida["seletivo"],
                "classe_iobc": est_escolhida["classe_iobc_coccinellidae"],
                "ids_cobertos_no_plano": sorted(cobertas),
                "momento_aplicacao": est_escolhida["momento_aplicacao"],
            }
        )
        pendentes -= cobertas
        candidatas.remove(est_escolhida)

    return plano


def analisar_deteccoes(
    ids_detectados: Iterable[int],
    db_path: Path = DB_PATH,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Recebe qualquer iterável de IDs detectados pelo YOLO (set, list ou tuple, ex.: {0, 1, 4, 8})
    e retorna duas estruturas serializáveis em JSON prontas para terminal ou GUI:
      1) fichas_individuais: ficha agronômica completa de cada classe detectada.
      2) cruzamento_mip: alertas de preservação/coexistência, ranking de estratégias
         e plano combinado mínimo cobrindo 100% das pragas detectadas.
    """
    ids_unicos = sorted({int(i) for i in ids_detectados})

    if not ids_unicos:
        return [], {
            "total_classes_praga": 0,
            "total_especies_unicas_praga": 0,
            "ids_invalidos": [],
            "inimigos_naturais_detectados": [],
            "alerta_preservacao": None,
            "alerta_multiplos_grupos": None,
            "estrategias_prioritarias": [],
            "estrategias_evitar_com_beneficos": [],
            "plano_combinado_recomendado": [],
        }

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    placeholders = ",".join("?" for _ in ids_unicos)
    rows = cur.execute(
        f"SELECT * FROM especies WHERE id IN ({placeholders}) ORDER BY id",
        ids_unicos,
    ).fetchall()

    fichas_individuais = [dict(r) for r in rows]
    ids_encontrados = {f["id"] for f in fichas_individuais}
    ids_invalidos = [i for i in ids_unicos if i not in ids_encontrados]

    pragas = [f for f in fichas_individuais if f["tipo"] == "PRAGA"]
    inimigos_naturais = [f for f in fichas_individuais if f["tipo"] == "INIMIGO_NATURAL"]
    especie_por_id = {p["id"]: p["especie_base"] for p in pragas}
    especies_unicas_praga = set(especie_por_id.values())

    alerta_preservacao = None
    if inimigos_naturais:
        nomes_beneficos = ", ".join(i["nome_popular"] for i in inimigos_naturais)
        alerta_preservacao = (
            f"ATENÇÃO: {nomes_beneficos} detectado(s)! "
            "NÃO pulverizar visando esta espécie. Priorizar estratégias seletivas (Classe 1 IOBC / biológicas) "
            "e evitar piretroides, organofosforados, misturas de amplo espectro e excesso de IRAC 5/15."
        )

    estrategias_prioritarias = []
    estrategias_evitar = []
    plano_combinado = []
    alerta_multiplos_grupos = None

    if pragas:
        praga_ids = [p["id"] for p in pragas]
        ph_pragas = ",".join("?" for _ in praga_ids)

        ordenacao = (
            "ORDER BY m.seletivo_inimigos_naturais DESC, cobertura_especies DESC, cobertura_classes DESC, m.id ASC"
            if inimigos_naturais
            else "ORDER BY cobertura_especies DESC, cobertura_classes DESC, m.seletivo_inimigos_naturais DESC, m.id ASC"
        )

        query = f"""
            SELECT
                m.id,
                m.nome,
                m.categoria,
                m.grupo_irac,
                m.seletivo_inimigos_naturais,
                m.classe_iobc_coccinellidae,
                m.momento_aplicacao,
                m.descricao,
                COUNT(DISTINCT e.id) AS cobertura_classes,
                COUNT(DISTINCT e.especie_base) AS cobertura_especies,
                GROUP_CONCAT(e.id, ',') AS ids_atendidos,
                GROUP_CONCAT(e.nome_popular, ', ') AS pragas_atendidas
            FROM estrategias_mip m
            JOIN especie_estrategia ee ON ee.estrategia_id = m.id
            JOIN especies e ON e.id = ee.especie_id
            WHERE ee.especie_id IN ({ph_pragas})
            GROUP BY m.id
            {ordenacao}
        """
        est_rows = cur.execute(query, praga_ids).fetchall()

        total_classes = len(pragas)
        total_especies = len(especies_unicas_praga)

        for r in est_rows:
            ids_set = {int(x) for x in r["ids_atendidos"].split(",")}
            item = {
                "estrategia_id": r["id"],
                "estrategia": r["nome"],
                "categoria": r["categoria"],
                "grupo_irac": r["grupo_irac"],
                "seletivo": bool(r["seletivo_inimigos_naturais"]),
                "classe_iobc_coccinellidae": r["classe_iobc_coccinellidae"],
                "cobertura_classes": r["cobertura_classes"],
                "cobertura_especies": r["cobertura_especies"],
                "percentual_cobertura_especies": round((r["cobertura_especies"] / total_especies) * 100, 1),
                "percentual_cobertura_classes": round((r["cobertura_classes"] / total_classes) * 100, 1),
                "ids_atendidos_set": ids_set,
                "ids_atendidos": sorted(ids_set),
                "pragas_atendidas": r["pragas_atendidas"],
                "momento_aplicacao": r["momento_aplicacao"],
                "descricao": r["descricao"],
            }
            estrategias_prioritarias.append(item)
            if inimigos_naturais and not item["seletivo"]:
                estrategias_evitar.append(
                    f"{item['estrategia']} ({item['classe_iobc_coccinellidae']})"
                )

        plano_combinado = _montar_plano_combinado(
            set(praga_ids),
            especie_por_id,
            estrategias_prioritarias,
            priorizar_seletivos=bool(inimigos_naturais),
        )

        # Remove o set interno para manter saída 100% compatível com JSON na Etapa 5 (GUI)
        for item in estrategias_prioritarias:
            del item["ids_atendidos_set"]

        if len(plano_combinado) > 1:
            grupos = sorted({p["grupo_funcional"] for p in pragas})
            alerta_multiplos_grupos = (
                f"Coexistência de grupos distintos ({', '.join(grupos)}): "
                "nenhuma estratégia única cobre 100% dos alvos detectados; seguir o plano combinado abaixo "
                "e checar compatibilidade em tanque (evitar misturar fungos entomopatogênicos com fungicidas/químicos tóxicos)."
            )

    conn.close()

    cruzamento_mip = {
        "total_classes_praga": len(pragas),
        "total_especies_unicas_praga": len(especies_unicas_praga),
        "ids_invalidos": ids_invalidos,
        "inimigos_naturais_detectados": [i["nome_cientifico"] for i in inimigos_naturais],
        "alerta_preservacao": alerta_preservacao,
        "alerta_multiplos_grupos": alerta_multiplos_grupos,
        "estrategias_prioritarias": estrategias_prioritarias,
        "estrategias_evitar_com_beneficos": estrategias_evitar,
        "plano_combinado_recomendado": plano_combinado,
    }

    return fichas_individuais, cruzamento_mip


def _exibir_relatorio_terminal(titulo: str, ids: Iterable[int]) -> None:
    fichas, mip = analisar_deteccoes(ids)
    print(f"\n================ {titulo} | IDs: {list(ids)} ================")

    if mip["ids_invalidos"]:
        print(f"[AVISO] IDs ignorados (fora do data.yaml): {mip['ids_invalidos']}")

    print("\n--- 1. FICHAS INDIVIDUAIS ---")
    for f in fichas:
        tag = "[BENÉFICO]" if f["tipo"] == "INIMIGO_NATURAL" else "[PRAGA]"
        print(f"{tag} ID {f['id']} - {f['nome_popular']} ({f['nome_cientifico']}) | {f['status_praga']}")
        print(f"   Nível de Ação : {f['nivel_acao']}")
        print(f"   Recomendação  : {f['recomendacao_individual']}")

    print("\n--- 2. CRUZAMENTO MIP ---")
    if mip["alerta_preservacao"]:
        print(f"*** {mip['alerta_preservacao']} ***")
    if mip["alerta_multiplos_grupos"]:
        print(f"[COEXISTÊNCIA] {mip['alerta_multiplos_grupos']}")

    if mip["estrategias_prioritarias"]:
        print("\nTop estratégias ranqueadas:")
        for idx, est in enumerate(mip["estrategias_prioritarias"][:5], start=1):
            sel_txt = "Sim" if est["seletivo"] else "Não"
            print(
                f"  {idx}. {est['estrategia']} [{est['grupo_irac']}] "
                f"| Espécies: {est['cobertura_especies']}/{mip['total_especies_unicas_praga']} "
                f"({est['percentual_cobertura_especies']}%) | Seletivo: {sel_txt} ({est['classe_iobc_coccinellidae']})"
            )
            print(f"     Alvos   : {est['pragas_atendidas']}")
            print(f"     Momento : {est['momento_aplicacao']}")

        print("\nPlano combinado recomendado (100% das pragas detectadas):")
        for passo, item in enumerate(mip["plano_combinado_recomendado"], start=1):
            print(
                f"  Passo {passo}: {item['estrategia']} -> IDs {item['ids_cobertos_no_plano']} "
                f"| Seletivo: {'Sim' if item['seletivo'] else 'Não'}"
            )

    if mip["estrategias_evitar_com_beneficos"]:
        print("\nEvitar devido à presença de inimigo natural:")
        for evitar in mip["estrategias_evitar_com_beneficos"]:
            print(f"  - {evitar}")


if __name__ == "__main__":
    criar_e_popular_banco()
    print(f"Banco SQLite auditado criado com sucesso em: {DB_PATH}")

    _exibir_relatorio_terminal("Cenário 1: Misto c/ Joaninha", {0, 1, 4, 8})
    _exibir_relatorio_terminal("Cenário 2: Complexo de Lagartas", [0, 11])
    _exibir_relatorio_terminal("Cenário 3: Percevejos (Adultos + Ninfas)", (3, 4, 5, 8, 9))
    _exibir_relatorio_terminal("Cenário 4: Joaninha + Molusco", {1, 6})
    _exibir_relatorio_terminal("Cenário 5: Coleópteros + Gafanhoto + Joaninha", {1, 2, 7, 10})