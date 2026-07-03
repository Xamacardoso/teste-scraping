import re
import asyncio
from urllib.parse import urlparse
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode

class NewsScraperService:
    # Palavras-chave criminais oficiais exigidas na especificação
    KEYWORDS = [
        "homicídio", "latrocínio", "feminicídio", "assassinato", 
        "morte violenta", "morte violenta intencional", "executado", "executada", 
        "morto a tiros", "morta a tiros", "morto a facadas", "morta a facadas", 
        "corpo encontrado", "crime de morte", "arma de fogo", "arma branca", 
        "disparos de arma de fogo", "mulher morta", "homem morto", "jovem morto", 
        "adolescente morto", "foi assassinado", "foi assassinada", 
        "vítima morreu no local", "não resistiu aos ferimentos", "sequestro"
    ]
    
    # Dicionário de portais locais definidos no requisito
    PORTALS = {
        'cidadeverde': {'name': 'Cidade Verde', 'url': 'https://cidadeverde.com/'},
        '180graus': {'name': '180graus', 'url': 'https://180graus.com/'},
        'g1_pi': {'name': 'G1 Piauí', 'url': 'https://g1.globo.com/pi/piaui/'},
        'meionews': {'name': 'Meio News', 'url': 'https://www.meionews.com/'},
        'rp50': {'name': 'RP50', 'url': 'https://rp50.com.br/'},
        'lupa1': {'name': 'Lupa1', 'url': 'https://lupa1.com.br/'},
        'jornalparnaiba': {'name': 'Jornal da Parnaíba', 'url': 'https://www.jornaldaparnaiba.com/'},
        'blogdobsilva': {'name': 'Blog do B Silva', 'url': 'https://blogdobsilva.com.br/'},
        'portalcostanorte': {'name': 'Portal Costa Norte', 'url': 'https://portalcostanorte.com/'},
        'tribunaparnaiba': {'name': 'Tribuna de Parnaíba', 'url': 'https://www.tribunadeparnaiba.com/'},
        'folhaparnaiba': {'name': 'Folha de Parnaíba', 'url': 'https://folhadeparnaiba.com/'},
        'portalgurgueia': {'name': 'Portal Gurgueia', 'url': 'https://portalgurgueia.com/'},
        'portalb1': {'name': 'Portal B1', 'url': 'https://www.portalb1.com/'},
        'reporteralessandroguerra': {'name': 'Repórter Alessandro Guerra', 'url': 'https://www.reporteralessandroguerra.com/'},
        'somosnoticia': {'name': 'Somos Notícia', 'url': 'https://somosnoticia.com.br/noticias/cidades/corrente/'},
        'portalcorrente': {'name': 'Portal Corrente', 'url': 'https://portalcorrente.com.br/'},
        'revistaaz': {'name': 'Revista Az', 'url': 'https://revistaaz.com.br/'},
        'redepiaui': {'name': 'Rede Piauí', 'url': 'https://redepiaui.com/noticias/'},
        'riachaonet': {'name': 'Riachão Net', 'url': 'https://www.riachaonet.com.br/portal/'},
        'picos40graus': {'name': 'Picos 40 Graus', 'url': 'https://www.picos40graus.com.br/site/'},
        'grandepicos': {'name': 'Grande Picos', 'url': 'https://grandepicos.com.br/'},
        'florianonews': {'name': 'Floriano News', 'url': 'https://www.florianonews.com/'},
        'piauinoticias': {'name': 'Piauí Notícias', 'url': 'https://piauinoticias.com/'},
        'piripirireporter': {'name': 'Piripiri Repórter', 'url': 'https://piripirireporter.com/'},
        'ipiauui': {'name': 'iPiauí', 'url': 'https://www.ipiaui.com/'},
        'portalp2': {'name': 'Portal P2', 'url': 'https://www.portalp2.com/'},
        'portaldorurik': {'name': 'Portal do Rurik', 'url': 'https://portaldorurik.blogspot.com/'}
    }

    @classmethod
    def check_pertinence(cls, text):
        """
        Verifica se o texto contém alguma das palavras-chave criminais (case-insensitive).
        Retorna uma lista com os termos encontrados.
        """
        if not text:
            return []
        
        text_lower = text.lower()
        matched = []
        for kw in cls.KEYWORDS:
            if kw.lower() in text_lower:
                matched.append(kw)
        return matched

    @classmethod
    def is_likely_article(cls, href, base_url):
        """
        Aplica heurísticas para descartar links que não são artigos (css, js, categorias, etc).
        """
        if not href:
            return False
        
        parsed_base = urlparse(base_url)
        parsed_href = urlparse(href)
        
        # Filtra links externos
        href_domain = parsed_href.netloc or parsed_base.netloc
        if href_domain != parsed_base.netloc:
            return False
            
        path = parsed_href.path.lower()
        
        # Filtra assets estáticos
        if any(path.endswith(ext) for ext in ['.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.pdf', '.mp3', '.mp4']):
            return False
            
        # Filtra páginas institucionais ou de categorias
        if any(pattern in path for pattern in [
            '/categoria/', '/tags/', '/author/', '/contato', '/sobre', '/anuncie', 
            '/politica-de-privacidade', '/search', '/archive', '/feed'
        ]):
            return False
            
        # Links de matérias costumam ter caminhos profundos ou extensão html
        if len(path.strip('/')) < 8:
            return False
            
        return True

    @classmethod
    async def mine_portal(cls, portal_key, crawler, max_articles=3, bypass_cache=True, progress_callback=None, custom_url=None, data_inicio=None, data_fim=None):
        """
        Realiza a mineração em um único portal filtrando por datas opcionais.
        """
        if custom_url:
            name = "Página Personalizada"
            url = custom_url
        else:
            portal_info = cls.PORTALS.get(portal_key)
            if not portal_info:
                return []
            name = portal_info['name']
            url = portal_info['url']

        
        if progress_callback:
            await progress_callback(f"Conectando a {name} ({url})...")
            
        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS if bypass_cache else CacheMode.ENABLED,
            page_timeout=15000,
        )
        
        try:
            home_result = await crawler.arun(url=url, config=run_config)
            if not home_result.success:
                if progress_callback:
                    await progress_callback(f"⚠️ Falha ao obter home de {name}: {home_result.error_message}")
                return []
                
            # Extrai links
            links = []
            if home_result.links and isinstance(home_result.links, dict):
                internal = home_result.links.get('internal', [])
                for link in internal:
                    if isinstance(link, dict):
                        href = link.get('href', '')
                        if cls.is_likely_article(href, url) and href not in links:
                            links.append(href)
            
            # Fallback caso result.links esteja vazio (regex simples no markdown)
            if not links:
                md = home_result.markdown or ''
                matches = re.findall(r'\[.*?\]\((https?://[^\s\)]+)\)', md)
                for href in matches:
                    if cls.is_likely_article(href, url) and href not in links:
                        links.append(href)
            
            # Limita a busca para os 8 primeiros links candidatos da home
            links = links[:8]
            
            if progress_callback:
                await progress_callback(f"Encontrados {len(links)} links candidatos em {name}. Varrendo artigos...")
                
            results = []
            scanned_count = 0
            
            for article_url in links:
                if scanned_count >= max_articles:
                    break
                    
                try:
                    article_config = CrawlerRunConfig(
                        cache_mode=CacheMode.BYPASS if bypass_cache else CacheMode.ENABLED,
                        page_timeout=10000,
                    )
                    article_res = await crawler.arun(url=article_url, config=article_config)
                    
                    if article_res.success and article_res.markdown:
                        title = ''
                        if article_res.metadata and isinstance(article_res.metadata, dict):
                            title = article_res.metadata.get('title', '')
                            
                        if not title:
                            # Fallback para gerar um título amigável com base no link
                            title = article_url.split('/')[-1].replace('-', ' ').replace('_', ' ').replace('.html', '').title()
                            
                        content = article_res.markdown
                        
                        # Verifica relevância criminal
                        matched_kws = cls.check_pertinence(title + "\n" + content)
                        
                        date_str = article_res.metadata.get('date') if article_res.metadata else None
                        is_valid_date = True
                        if date_str and data_inicio and data_fim:
                            try:
                                from dateutil import parser as date_parser
                                parsed_date = date_parser.parse(date_str)
                                if parsed_date.tzinfo is None:
                                    from datetime import timezone as dt_timezone
                                    parsed_date = parsed_date.replace(tzinfo=dt_timezone.utc)
                                
                                if not (data_inicio <= parsed_date <= data_fim):
                                    is_valid_date = False
                            except Exception:
                                pass # Keep it if we can't parse

                        if matched_kws and is_valid_date:
                            if progress_callback:
                                await progress_callback(f"🎯 Matéria relevante identificada em {name}! Título: {title[:50]}...")
                            
                            results.append({
                                'url': article_url,
                                'titulo': title[:1000],
                                'fonte': name,
                                'conteudo': content,
                                'palavras_chave_encontradas': matched_kws,
                                'data_publicacao': date_str
                            })
                            scanned_count += 1
                except Exception as e:
                    # Continua varrendo outros links caso um dê erro
                    continue
                    
            return results
            
        except Exception as e:
            if progress_callback:
                await progress_callback(f"❌ Erro ao processar portal {name}: {str(e)}")
            return []

    @classmethod
    def get_simulated_articles(cls):
        """
        Retorna matérias simuladas com termos policiais para teste rápido do analista.
        """
        import random
        
        return [
            {
                'url': 'https://g1.globo.com/pi/piaui/noticia/2026/07/02/policia-investiga-caso-de-feminicidio-na-zona-norte-de-teresina.html',
                'titulo': 'Polícia investiga suspeito de feminicídio na Zona Norte de Teresina',
                'fonte': 'G1 Piauí',
                'conteudo': 'O crime aconteceu na noite desta quarta-feira. A vítima foi assassinada dentro de sua residência com disparos de arma de fogo. Vizinhos relataram barulhos de tiros. O suspeito fugiu e a polícia militar realiza buscas para localizá-lo. O caso está sendo conduzido pelo Departamento de Homicídios e Proteção à Pessoa (DHPP).',
                'palavras_chave_encontradas': ['feminicídio', 'arma de fogo', 'homicídio', 'foi assassinada'],
                'data_publicacao': '02/07/2026'
            },
            {
                'url': 'https://cidadeverde.com/noticias/seguranca/homem-e-morto-a-tiros-durante-assalto-em-parnaiba-configurando-latrocinio',
                'titulo': 'Homem é morto a tiros durante assalto em Parnaíba configurando suspeita de latrocínio',
                'fonte': 'Cidade Verde',
                'conteudo': 'Um jovem de 24 anos foi morto a tiros na manhã de hoje no bairro Piauí, em Parnaíba. Segundo a polícia civil, dois criminosos anunciaram o assalto para roubar a motocicleta da vítima. O jovem reagiu e acabou sendo executado no local. Os assaltantes fugiram sem levar o veículo. A vítima morreu no local.',
                'palavras_chave_encontradas': ['morto a tiros', 'latrocínio', 'executado', 'vítima morreu no local'],
                'data_publicacao': '02/07/2026'
            },
            {
                'url': 'https://rp50.com.br/corpo-encontrado-com-marcas-de-arma-branca-na-zona-sul',
                'titulo': 'Corpo de homem é encontrado com marcas de arma branca na Zona Sul',
                'fonte': 'RP50',
                'conteudo': 'Na tarde de ontem, moradores do bairro Promorar encontraram um corpo de um homem de cerca de 30 anos jogado em um matagal. De acordo com a perícia técnica, a vítima apresentava diversas lesões provocadas por arma branca (faca). Trata-se de um claro crime de morte violenta intencional.',
                'palavras_chave_encontradas': ['corpo encontrado', 'homem morto', 'arma branca', 'morte violenta intencional', 'crime de morte'],
                'data_publicacao': '01/07/2026'
            },
            {
                'url': 'https://lupa1.com.br/empresario-e-vitima-de-sequestro-relampago-no-centro',
                'titulo': 'Empresário é vítima de sequestro relâmpago no centro da cidade',
                'fonte': 'Lupa1',
                'conteudo': 'Um empresário de 45 anos viveu momentos de pânico ao ser rendido por criminosos armados. A vítima foi abordada ao sair do seu estabelecimento. Os bandidos portando arma de fogo anunciaram o sequestro e levaram a vítima em seu próprio carro. Ele foi liberado horas depois, mas não resistiu aos ferimentos emocionais. Os criminosos roubaram pertences e dinheiro.',
                'palavras_chave_encontradas': ['sequestro', 'arma de fogo'],
                'data_publicacao': '02/07/2026'
            }
        ]
