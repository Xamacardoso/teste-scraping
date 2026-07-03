# Usar imagem oficial do Playwright com Python pré-configurado
FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

# Configurar diretório de trabalho
WORKDIR /app

# Impedir que o Python grave arquivos .pyc no disco e buferize o stdout
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# Instalar dependências de sistema se necessário
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements e instalar dependências Python
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Garantir a instalação do browser Chromium no local correto para o container
RUN playwright install chromium

# Copiar o restante do código do projeto
COPY . /app/

# Expor a porta que o Django usará
EXPOSE 8000

# Executar migrações e iniciar o servidor de desenvolvimento do Django
CMD ["sh", "-c", "python manage.py migrate && python manage.py runserver 0.0.0.0:8000"]
