import type { PulseVideoItem, PulseNewsItem, PulseTrendItem, PulseTechItem, PulseRadarItem, PulseResourceCard } from '@/types/pulse'

// Public editorial data only. Titles are descriptions in Portuguese, authors and URLs are verified.
// No unmeasured views, trend scores, relative publication times or live-data assertions.
export const PUBLIC_PULSE_VIDEOS: PulseVideoItem[] = [
  {
    "id": "v-public-1",
    "title": "Transformers: a tecnologia por trás dos LLMs",
    "description": "Explicação visual da arquitetura transformer e das representações de linguagem.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": "2024-04-07",
    "url": "https://www.youtube.com/watch?v=wjZofJX0v4M",
    "youtubeId": "wjZofJX0v4M",
    "thumbnailUrl": "https://i.ytimg.com/vi/wjZofJX0v4M/hqdefault.jpg",
    "channelName": "3Blue1Brown",
    "source": "YouTube / 3Blue1Brown · Conteúdo original em inglês",
    "isFeatured": true,
    "queueOrder": 1
  },
  {
    "id": "v-public-2",
    "title": "O futuro dos fluxos de trabalho com agentes de IA",
    "description": "Andrew Ng explora o potencial dos fluxos agentivos e da execução iterativa.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=sal78ACtGTc",
    "youtubeId": "sal78ACtGTc",
    "thumbnailUrl": "https://i.ytimg.com/vi/sal78ACtGTc/hqdefault.jpg",
    "channelName": "Sequoia Capital · Andrew Ng",
    "source": "YouTube / Sequoia Capital · Andrew Ng · Conteúdo original em inglês",
    "isFeatured": false,
    "queueOrder": 2
  },
  {
    "id": "v-public-3",
    "title": "Introdução aos grandes modelos de linguagem",
    "description": "Palestra de introdução a LLMs, treinamento e riscos da tecnologia.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": "2023-11-22",
    "url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
    "youtubeId": "zjkBMFhNj_g",
    "thumbnailUrl": "https://i.ytimg.com/vi/zjkBMFhNj_g/hqdefault.jpg",
    "channelName": "Andrej Karpathy",
    "source": "YouTube / Andrej Karpathy · Conteúdo original em inglês",
    "isFeatured": false,
    "queueOrder": 3
  },
  {
    "id": "v-public-4",
    "title": "RAG: fundamentos e técnicas avançadas",
    "description": "Curso sobre recuperação de informações e geração aumentada.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": "2024-08-01",
    "url": "https://www.youtube.com/watch?v=ea2W8IogX80",
    "youtubeId": "ea2W8IogX80",
    "thumbnailUrl": "https://i.ytimg.com/vi/ea2W8IogX80/hqdefault.jpg",
    "channelName": "freeCodeCamp.org",
    "source": "YouTube / freeCodeCamp.org · Conteúdo original em inglês",
    "isFeatured": false,
    "queueOrder": 4
  },
  {
    "id": "v-public-5",
    "title": "O que é uma rede neural?",
    "description": "Introdução visual a neurônios, camadas e pesos.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": "2017-10-05",
    "url": "https://www.youtube.com/watch?v=aircAruvnKk",
    "youtubeId": "aircAruvnKk",
    "thumbnailUrl": "https://i.ytimg.com/vi/aircAruvnKk/hqdefault.jpg",
    "channelName": "3Blue1Brown",
    "source": "YouTube / 3Blue1Brown · Conteúdo original em inglês",
    "isFeatured": false,
    "queueOrder": 5
  },
  {
    "id": "v-public-6",
    "title": "RAG do zero com Python",
    "description": "Tutorial prático de RAG apresentado por um engenheiro da LangChain.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": "2024-04-17",
    "url": "https://www.youtube.com/watch?v=sVcwVQRHIc8",
    "youtubeId": "sVcwVQRHIc8",
    "thumbnailUrl": "https://i.ytimg.com/vi/sVcwVQRHIc8/hqdefault.jpg",
    "channelName": "freeCodeCamp.org",
    "source": "YouTube / freeCodeCamp.org · Conteúdo original em inglês",
    "isFeatured": false,
    "queueOrder": 6
  },
  {
    "id": "v-radar-7xTGNNLPyMI",
    "title": "Deep Dive into LLMs like ChatGPT",
    "description": "Visão aprofundada de modelos de linguagem e seu funcionamento.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=7xTGNNLPyMI",
    "youtubeId": "7xTGNNLPyMI",
    "thumbnailUrl": "https://i.ytimg.com/vi/7xTGNNLPyMI/hqdefault.jpg",
    "channelName": "Andrej Karpathy",
    "source": "YouTube / Andrej Karpathy · Conteúdo original em inglês",
    "queueOrder": 7
  },
  {
    "id": "v-radar-KsHOdr5UYZ0",
    "title": "AI 101 with Brandon Leshchinskiy",
    "description": "Introdução à inteligência artificial para estudantes.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=KsHOdr5UYZ0",
    "youtubeId": "KsHOdr5UYZ0",
    "thumbnailUrl": "https://i.ytimg.com/vi/KsHOdr5UYZ0/hqdefault.jpg",
    "channelName": "MIT OpenCourseWare",
    "source": "YouTube / MIT OpenCourseWare · Conteúdo original em inglês",
    "queueOrder": 8
  },
  {
    "id": "v-radar-nilwEge6jDA",
    "title": "Simulando Conversas Humanas - @CursoemVideo Inteligência Artificial",
    "description": "Aula introdutória sobre conversas e inteligência artificial.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=nilwEge6jDA",
    "youtubeId": "nilwEge6jDA",
    "thumbnailUrl": "https://i.ytimg.com/vi/nilwEge6jDA/hqdefault.jpg",
    "channelName": "Curso em Vídeo",
    "source": "YouTube / Curso em Vídeo · Conteúdo original em português",
    "queueOrder": 9
  },
  {
    "id": "v-radar-5tigibIvyFo",
    "title": "AI Agents for Beginners – From Architecture to a Working Sales & Lead Enrichment Agent",
    "description": "Curso de arquitetura e implementação de um agente aplicado.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=5tigibIvyFo",
    "youtubeId": "5tigibIvyFo",
    "thumbnailUrl": "https://i.ytimg.com/vi/5tigibIvyFo/hqdefault.jpg",
    "channelName": "freeCodeCamp.org",
    "source": "YouTube / freeCodeCamp.org · Conteúdo original em inglês",
    "queueOrder": 10
  },
  {
    "id": "v-radar-Zy7EXDONlTY",
    "title": "Agentic AI – Complete Course for Beginners",
    "description": "Formação introdutória sobre IA agentiva.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=Zy7EXDONlTY",
    "youtubeId": "Zy7EXDONlTY",
    "thumbnailUrl": "https://i.ytimg.com/vi/Zy7EXDONlTY/hqdefault.jpg",
    "channelName": "freeCodeCamp.org",
    "source": "YouTube / freeCodeCamp.org · Conteúdo original em inglês",
    "queueOrder": 11
  },
  {
    "id": "v-radar-PqVbypvxDto",
    "title": "The future of intelligence | Demis Hassabis (Co-founder and CEO of DeepMind)",
    "description": "Conversa sobre pesquisa e futuro da inteligência artificial.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=PqVbypvxDto",
    "youtubeId": "PqVbypvxDto",
    "thumbnailUrl": "https://i.ytimg.com/vi/PqVbypvxDto/hqdefault.jpg",
    "channelName": "Google DeepMind",
    "source": "YouTube / Google DeepMind · Conteúdo original em inglês",
    "queueOrder": 12
  },
  {
    "id": "v-radar-V04bm-3d6EQ",
    "title": "When millions of AI agents meet",
    "description": "Discussão sobre agentes e interação entre sistemas.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=V04bm-3d6EQ",
    "youtubeId": "V04bm-3d6EQ",
    "thumbnailUrl": "https://i.ytimg.com/vi/V04bm-3d6EQ/hqdefault.jpg",
    "channelName": "Google DeepMind",
    "source": "YouTube / Google DeepMind · Conteúdo original em inglês",
    "queueOrder": 13
  },
  {
    "id": "v-radar-OhI005_aJkA",
    "title": "Full Course (Lessons 1-10) AI Agents for Beginners",
    "description": "Curso de agentes com dez lições.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=OhI005_aJkA",
    "youtubeId": "OhI005_aJkA",
    "thumbnailUrl": "https://i.ytimg.com/vi/OhI005_aJkA/hqdefault.jpg",
    "channelName": "Microsoft Developer",
    "source": "YouTube / Microsoft Developer · Conteúdo original em inglês",
    "queueOrder": 14
  },
  {
    "id": "v-radar-RaSxjr6F_eI",
    "title": "Usando IA para estudar e aprender - Curso em Vídeo IA",
    "description": "Aplicação de IA nos estudos, em português.",
    "category": "videos",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.youtube.com/watch?v=RaSxjr6F_eI",
    "youtubeId": "RaSxjr6F_eI",
    "thumbnailUrl": "https://i.ytimg.com/vi/RaSxjr6F_eI/hqdefault.jpg",
    "channelName": "Curso em Vídeo",
    "source": "YouTube / Curso em Vídeo · Conteúdo original em português",
    "queueOrder": 15
  }
]
export const PUBLIC_PULSE_NEWS: PulseNewsItem[] = [
  {
    "id": "n-openai",
    "title": "OpenAI — Notícias oficiais",
    "description": "Anúncios, pesquisas e atualizações publicados pela OpenAI.",
    "category": "news",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://openai.com/news/",
    "youtubeId": null,
    "source": "OpenAI"
  },
  {
    "id": "n-deepmind",
    "title": "Google DeepMind — Notícias",
    "description": "Pesquisas e novidades em inteligência artificial diretamente do laboratório.",
    "category": "news",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://deepmind.google/blog/",
    "youtubeId": null,
    "source": "Google DeepMind"
  },
  {
    "id": "n-anthropic",
    "title": "Anthropic — Newsroom",
    "description": "Pesquisas, atualizações e anúncios oficiais.",
    "category": "news",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://www.anthropic.com/news",
    "youtubeId": null,
    "source": "Anthropic"
  },
  {
    "id": "n-hf",
    "title": "Hugging Face — Blog",
    "description": "Artigos, modelos abertos e demonstrações publicados na comunidade.",
    "category": "news",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://huggingface.co/blog",
    "youtubeId": null,
    "source": "Hugging Face"
  }
]
export const PUBLIC_PULSE_TRENDS: PulseTrendItem[] = [
  {
    "id": "t-agentes",
    "title": "Agentes de IA e automação multiagente",
    "description": "Entenda como modelos usam ferramentas e fluxos supervisionados. Tema de estudo, sem indicador de mercado medido.",
    "category": "trends",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/",
    "youtubeId": null,
    "source": "OpenAI · guia",
    "direction": "Em observação",
    "rank": 1
  },
  {
    "id": "t-ml",
    "title": "Aprendizado de máquina e análise de dados",
    "description": "Estude conceitos e exercícios práticos que sustentam sistemas de IA.",
    "category": "trends",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://developers.google.com/machine-learning/crash-course?hl=pt-br",
    "youtubeId": null,
    "source": "Google for Developers",
    "direction": "Em observação",
    "rank": 2
  },
  {
    "id": "t-rag",
    "title": "RAG corporativo e IA aplicada",
    "description": "Aprenda a fundamentar respostas em fontes e documentos relevantes.",
    "category": "trends",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://learn.microsoft.com/pt-br/training/paths/ai-concepts/",
    "youtubeId": null,
    "source": "Microsoft Learn",
    "direction": "Em observação",
    "rank": 3
  },
  {
    "id": "t-generativa",
    "title": "IA generativa na prática",
    "description": "Explore usos de modelos generativos e a criação de aplicações.",
    "category": "trends",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://github.com/microsoft/generative-ai-for-beginners",
    "youtubeId": null,
    "source": "Microsoft · GitHub",
    "direction": "Em observação",
    "rank": 4
  }
]
export const PUBLIC_PULSE_TECH: PulseTechItem[] = [
  {
    "id": "te-langgraph",
    "title": "LangGraph",
    "description": "Estruture fluxos de agentes com execução e estado controlados.",
    "category": "tech",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://docs.langchain.com/oss/python/langgraph/overview",
    "youtubeId": null,
    "source": "LangChain",
    "providerOrOrg": "LangChain",
    "tags": [
      "Agentes",
      "Orquestração",
      "Python"
    ]
  },
  {
    "id": "te-hf",
    "title": "Ecossistema Hugging Face",
    "description": "Explore publicações sobre modelos, ferramentas e aprendizado de máquina.",
    "category": "tech",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://huggingface.co/blog",
    "youtubeId": null,
    "source": "Hugging Face",
    "providerOrOrg": "Hugging Face",
    "tags": [
      "Modelos",
      "Open source"
    ]
  },
  {
    "id": "te-ml",
    "title": "Machine learning responsável",
    "description": "Aprenda a avaliar dados, qualidade e justiça em modelos de ML.",
    "category": "tech",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://developers.google.com/machine-learning/crash-course/fairness?hl=pt-br",
    "youtubeId": null,
    "source": "Google for Developers",
    "providerOrOrg": "Google",
    "tags": [
      "Qualidade",
      "Segurança"
    ]
  },
  {
    "id": "te-apps",
    "title": "Aplicações de IA generativa",
    "description": "Lições e exemplos em Python e TypeScript para construir aplicações.",
    "category": "tech",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://github.com/microsoft/generative-ai-for-beginners",
    "youtubeId": null,
    "source": "Microsoft",
    "providerOrOrg": "Microsoft",
    "tags": [
      "LLM",
      "Código",
      "RAG"
    ]
  }
]
export const PUBLIC_PULSE_RADAR: PulseRadarItem[] = [
  {
    "id": "r-1",
    "title": "Agentes de IA e automação multiagente",
    "description": "Entenda como modelos usam ferramentas e fluxos supervisionados. Tema de estudo, sem indicador de mercado medido.",
    "category": "radar",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/",
    "youtubeId": null,
    "source": "OpenAI · guia",
    "rank": 1
  },
  {
    "id": "r-2",
    "title": "Aprendizado de máquina e análise de dados",
    "description": "Estude conceitos e exercícios práticos que sustentam sistemas de IA.",
    "category": "radar",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://developers.google.com/machine-learning/crash-course?hl=pt-br",
    "youtubeId": null,
    "source": "Google for Developers",
    "rank": 2
  },
  {
    "id": "r-3",
    "title": "RAG corporativo e IA aplicada",
    "description": "Aprenda a fundamentar respostas em fontes e documentos relevantes.",
    "category": "radar",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://learn.microsoft.com/pt-br/training/paths/ai-concepts/",
    "youtubeId": null,
    "source": "Microsoft Learn",
    "rank": 3
  },
  {
    "id": "r-4",
    "title": "IA generativa na prática",
    "description": "Explore usos de modelos generativos e a criação de aplicações.",
    "category": "radar",
    "label": "Curado",
    "publishedAt": null,
    "url": "https://github.com/microsoft/generative-ai-for-beginners",
    "youtubeId": null,
    "source": "Microsoft · GitHub",
    "rank": 4
  }
]
export const PUBLIC_PULSE_RESOURCES: PulseResourceCard[] = [
  {
    "id": "search",
    "title": "Busca inteligente",
    "description": "Encontre vídeos, fontes e temas dentro da curadoria pública.",
    "badgeText": "FILTROS AVANÇADOS",
    "iconName": "search",
    "href": "#pulse-toolbar"
  },
  {
    "id": "player",
    "title": "Vídeos na fonte original",
    "description": "Selecione na fila e abra o vídeo no canal oficial.",
    "badgeText": "PLAYER ORIGINAL",
    "iconName": "play",
    "href": "#pulse-main-player"
  },
  {
    "id": "curation",
    "title": "Canais e referências",
    "description": "Veja títulos e autores identificados, sem métricas inventadas.",
    "badgeText": "CURADORIA",
    "iconName": "check",
    "href": "#pulse-curated-videos"
  },
  {
    "id": "xara",
    "title": "Acesso do aluno",
    "description": "Estudantes convidados têm áreas de progresso e mentoria separadas.",
    "badgeText": "ACESSO PROTEGIDO",
    "iconName": "lock",
    "href": "/login?next=%2Fxpex%2Fpulse"
  }
]
