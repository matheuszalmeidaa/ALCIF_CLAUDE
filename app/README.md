# Alcif 🟣 — sua vida e finanças em jogo

Um app estilo **Duolingo + Nubank** para você registrar sua vida financeira e seus hábitos,
com mascote, streaks, XP, metas e um quadro de tarefas — focado em **experiência, diversão e progresso**.

> "A cada dia eu registro algo: furei na dieta do açúcar, estamos a X dias sem fazer besteira,
> bebi água, gastei tanto..." — a ideia é transformar isso num joguinho gostoso de manter.

![Início](docs/print-home.png)

## ✨ O que já tem (MVP funcional)

| Área | O que faz |
|------|-----------|
| 🏠 **Início** | Dashboard com o mascote **Zin**, que reage ao seu dia (bateu meta de água? furou o orçamento?). Resumo de água, gastos, melhor hábito e tarefas. Metas e conquistas. |
| 🔥 **Hábitos** | Crie hábitos ("Sem açúcar", "Sem rede social à noite"...). Marque ✅ quando mandar bem e ❌ quando furar. Mostra **"X dias sem furar"**, recorde e os últimos 7 dias — no estilo ofensiva do Duolingo. |
| 💧 **Água** | Meta diária, registro por copos, anel de progresso e **lembretes por horário** (notificação do navegador ou aviso na tela). |
| 💰 **Finanças** | Orçamento mensal, gastos por categoria (com gráfico de rosca), extrato, entradas e **meta de economia** (cofrinho). O mascote fica triste se você estourar o orçamento. |
| 🎯 **Metas** | Metas gerais com barra de progresso (ler livros, correr km, etc.). |
| 📋 **Quadro** | Kanban estilo Trello (A fazer / Fazendo / Feito) com **arrastar e soltar**, etiquetas e cores. |
| 🏆 **Gamificação** | XP, níveis, moedas 🪙, ofensiva de dias ativos 🔥, conquistas desbloqueáveis e confete nas vitórias. |

Funciona **offline**, é **instalável como app** (PWA) no celular e **tudo fica salvo só no seu aparelho** (localStorage) — nenhum dado sai do dispositivo.

## 🚀 Como rodar

Não precisa de build. Basta servir a pasta `app/` por HTTP:

```bash
cd app
python3 -m http.server 8080
# abra http://localhost:8080
```

> Abrir o `index.html` direto (file://) também funciona para o essencial,
> mas **lembretes por notificação e instalação como PWA** só funcionam via HTTP/HTTPS.

Para publicar (GitHub Pages, Vercel, Netlify): é só subir a pasta `app/` como site estático.

## 🧱 Estrutura

```
app/
├── index.html              # shell + onboarding + navegação
├── css/styles.css          # design system (claro/escuro, componentes, animações)
├── js/
│   ├── data.js             # estado, persistência, gamificação, conquistas, datas
│   ├── mascot.js           # o mascote Zin em SVG (com expressões)
│   ├── ui.js               # renderização de todas as telas e interações
│   └── app.js              # boot, onboarding, tema, lembretes de água
├── icons/                  # ícones do app (SVG)
├── manifest.webmanifest    # PWA
└── sw.js                   # service worker (cache offline)
```

Feito em **HTML + CSS + JavaScript puro** — zero dependências, zero backend. Fácil de evoluir.

## 🗺️ Ideias para as próximas versões

- Sincronização em nuvem / login (hoje é 100% local)
- Personagens e "evolução" do mascote conforme seus streaks
- Desafios semanais e ligas (estilo Duolingo)
- Importar extrato do banco (Open Finance / CSV)
- Relatórios e insights ("você gasta mais aos fins de semana")
- Notificações push reais (mesmo com o app fechado)
- Metas compartilhadas / quadro colaborativo

---

Feito com 💜 para transformar o dia a dia — vida e bolso — num jogo que dá vontade de jogar.
