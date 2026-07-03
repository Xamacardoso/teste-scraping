from django.db import models

class ScrapedPage(models.Model):
    url = models.URLField(max_length=2048)
    title = models.CharField(max_length=1000, blank=True, null=True)
    markdown = models.TextField(blank=True, null=True)
    screenshot = models.TextField(blank=True, null=True)  # Store base64 encoded screenshot image
    media_json = models.JSONField(default=list, blank=True)  # List of dictionaries: [{'src': ..., 'alt': ...}]
    links_json = models.JSONField(default=list, blank=True)  # List of dictionaries: [{'href': ..., 'text': ...}]
    word_count = models.IntegerField(default=0)
    execution_time = models.FloatField(default=0.0)
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title or self.url} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"

class MateriaMinada(models.Model):
    url = models.URLField(max_length=2048)
    titulo = models.CharField(max_length=1000)
    fonte = models.CharField(max_length=255)
    conteudo = models.TextField()
    palavras_chave_encontradas = models.JSONField(default=list)  # list of matched keywords
    data_publicacao = models.CharField(max_length=100, blank=True, null=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']

    def __str__(self):
        return f"[{self.fonte}] {self.titulo[:50]}..."
