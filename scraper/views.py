import time
import json
import asyncio
from datetime import datetime
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from scraper.models import ScrapedPage, MateriaMinada
from scraper.scraper_service import NewsScraperService

# crawl4ai imports
from crawl4ai import AsyncWebCrawler

async def scraper_home(request):
    """
    Renders the dashboard for the direct timestamp search.
    """
    portals_list = [{'key': k, 'name': v['name'], 'url': v['url']} for k, v in NewsScraperService.PORTALS.items()]
    
    context = {
        'portals': portals_list
    }
    return render(request, 'scraper/index.html', context)

@csrf_exempt
async def run_mining(request):
    """
    Executes the news mining process (either simulated or using Crawl4AI on real portals).
    Filters by the provided timestamps.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Apenas POST permitido.'}, status=405)
        
    try:
        data = json.loads(request.body)
        simulation = data.get('simulation', False)
        portal_keys = data.get('portals', [])
        bypass_cache = data.get('bypass_cache', True)
        custom_url = data.get('custom_url')
        
        data_inicio_str = data.get('data_inicio')
        data_fim_str = data.get('data_fim')
        
        if not data_inicio_str or not data_fim_str:
            return JsonResponse({'error': 'Data Inicial e Final são obrigatórias.'}, status=400)
            
        from django.utils.dateparse import parse_datetime
        from datetime import timezone as dt_timezone
        
        data_inicio = parse_datetime(data_inicio_str)
        data_fim = parse_datetime(data_fim_str)
        
        if not data_inicio or not data_fim:
             return JsonResponse({'error': 'Formato de data inválido.'}, status=400)
             
        if data_inicio.tzinfo is None:
            data_inicio = data_inicio.replace(tzinfo=dt_timezone.utc)
        if data_fim.tzinfo is None:
            data_fim = data_fim.replace(tzinfo=dt_timezone.utc)
        
        start_time = time.time()
        mined_count = 0
        new_articles = []
        
        if simulation:
            # Simulated mining mode using sample data
            simulated_data = NewsScraperService.get_simulated_articles()
            for art in simulated_data:
                # We could filter simulation by date as well, but since it's hardcoded data, 
                # we'll just insert it if it doesn't exist for the url.
                exists = await MateriaMinada.objects.filter(url=art['url']).aexists()
                if not exists:
                    materia = MateriaMinada(
                        url=art['url'],
                        titulo=art['titulo'],
                        fonte=art['fonte'],
                        conteudo=art['conteudo'],
                        palavras_chave_encontradas=art['palavras_chave_encontradas'],
                        data_publicacao=art['data_publicacao']
                    )
                    await materia.asave()
                    
                    new_articles.append({
                        'id': materia.id,
                        'url': materia.url,
                        'titulo': materia.titulo,
                        'fonte': materia.fonte,
                        'conteudo': materia.conteudo,
                        'palavras_chave_encontradas': materia.palavras_chave_encontradas,
                        'data_publicacao': materia.data_publicacao,
                        'criado_em': materia.criado_em.strftime('%d/%m/%Y %H:%M')
                    })
                    mined_count += 1
                    
            execution_time = round(time.time() - start_time, 2)
            return JsonResponse({
                'success': True,
                'simulated': True,
                'mined_count': mined_count,
                'new_articles': new_articles,
                'execution_time': execution_time
            })
            
        else:
            # Real mining using Crawl4AI
            if not portal_keys and not custom_url:
                return JsonResponse({'error': 'Nenhum portal selecionado para varredura ou URL personalizada ausente.'}, status=400)
                
            # Log helper
            progress_logs = []
            
            def log_progress(msg):
                progress_logs.append(msg)
                
            async with AsyncWebCrawler() as crawler:
                articles = []
                if custom_url:
                    # Single page scraping mode
                    articles_custom = await NewsScraperService.mine_portal(
                        portal_key=None,
                        crawler=crawler,
                        max_articles=2,
                        bypass_cache=bypass_cache,
                        progress_callback=lambda msg: asyncio.sleep(0.01), # Yield execution
                        custom_url=custom_url,
                        data_inicio=data_inicio,
                        data_fim=data_fim
                    )
                    articles.extend(articles_custom)
                else:
                    for pk in portal_keys:
                        # Crawl each portal up to 2 articles to optimize time
                        articles_portal = await NewsScraperService.mine_portal(
                            portal_key=pk,
                            crawler=crawler,
                            max_articles=2,
                            bypass_cache=bypass_cache,
                            progress_callback=lambda msg: asyncio.sleep(0.01), # Yield execution
                            data_inicio=data_inicio,
                            data_fim=data_fim
                        )
                        articles.extend(articles_portal)
                    
                for art in articles:
                        exists = await MateriaMinada.objects.filter(url=art['url']).aexists()
                        if not exists:
                            materia = MateriaMinada(
                                url=art['url'],
                                titulo=art['titulo'],
                                fonte=art['fonte'],
                                conteudo=art['conteudo'],
                                palavras_chave_encontradas=art['palavras_chave_encontradas'],
                                data_publicacao=art['data_publicacao']
                            )
                            await materia.asave()
                            
                            new_articles.append({
                                'id': materia.id,
                                'url': materia.url,
                                'titulo': materia.titulo,
                                'fonte': materia.fonte,
                                'conteudo': materia.conteudo,
                                'palavras_chave_encontradas': materia.palavras_chave_encontradas,
                                'data_publicacao': materia.data_publicacao,
                                'criado_em': materia.criado_em.strftime('%d/%m/%Y %H:%M')
                            })
                            mined_count += 1
                            
            execution_time = round(time.time() - start_time, 2)
            return JsonResponse({
                'success': True,
                'simulated': False,
                'mined_count': mined_count,
                'new_articles': new_articles,
                'execution_time': execution_time
            })
            
    except Exception as e:
        return JsonResponse({'error': f"Erro durante a mineração: {str(e)}"}, status=500)

async def get_materia_detail(request, pk):
    """
    Recupera os detalhes de uma matéria policial minerada.
    """
    try:
        m = await MateriaMinada.objects.aget(pk=pk)
        return JsonResponse({
            'id': m.id,
            'url': m.url,
            'titulo': m.titulo,
            'fonte': m.fonte,
            'conteudo': m.conteudo,
            'palavras_chave_encontradas': m.palavras_chave_encontradas,
            'data_publicacao': m.data_publicacao,
            'criado_em': m.criado_em.strftime('%d/%m/%Y %H:%M')
        })
    except MateriaMinada.DoesNotExist:
        return JsonResponse({'error': 'Matéria não encontrada.'}, status=404)
