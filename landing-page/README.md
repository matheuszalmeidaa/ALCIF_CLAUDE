# Landing Page — Dra. Nathally Rios

Landing page premium de alta conversão para a Dra. Nathally Rios, dentista em Itabuna/BA.
Página única, autossuficiente (HTML + CSS + JS inline), otimizada para agendamentos via WhatsApp.

## Como visualizar
Abra o arquivo `index.html` em qualquer navegador. Não requer build nem dependências.

## Como publicar
Basta hospedar a pasta em qualquer servidor estático (Vercel, Netlify, GitHub Pages, hospedagem tradicional).

## Personalizações rápidas

### 1. WhatsApp
No final do `index.html`, ajuste a constante:
```js
var WHATSAPP_NUMBER = "557333018311"; // 55 + DDD + número
```
> O número informado `(73) 3301-8311` é fixo. Se houver um **WhatsApp móvel** dedicado, substitua aqui — todos os botões de conversão usam este número automaticamente.

### 2. Fotos reais (prioridade)
A página usa **placeholders elegantes** onde entram as fotos reais. Coloque as imagens na pasta `assets/` e descomente as tags `<img>`:

| Local | Marcação no HTML | Sugestão de arquivo |
|-------|------------------|---------------------|
| Hero (topo) | `SUBSTITUIR: inserir a foto real da Dra. Nathally` | `assets/dra-nathally-hero.jpg` (proporção 4:5) |
| Seção "Sobre" | `SUBSTITUIR: foto profissional real` | `assets/dra-nathally-sobre.jpg` (proporção 3:4) |
| Antes/Depois | `SUBSTITUIR pelas imagens REAIS de antes/depois` | usar **apenas** fotos reais de casos clínicos |
| Instagram | `.insta-cell` | trocar o `<svg>` por `<img>` de posts reais |

**Importante:** não usar bancos de imagem ou pessoas geradas por IA como se fossem a profissional ou pacientes reais. Se não houver foto com qualidade suficiente, manter o placeholder de composição.

### 3. Mapa
O mapa aponta para o endereço do consultório via Google Maps embed. Ajuste a `src` do `<iframe>` na seção de localização se necessário.

## Estrutura da narrativa (conversão)
Atenção → Identificação → Solução → Autoridade → Especialidades → Prova social → Resultados → Localização → CTA final.

CTAs de WhatsApp posicionados em: Hero, após especialidades, após resultados, CTA final e barra fixa mobile.
