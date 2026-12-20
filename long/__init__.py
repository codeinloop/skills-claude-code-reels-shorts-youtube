"""Vídeo longo horizontal (YouTube 16:9, 4K) e palestra de câmera fixa. Skill: .claude/skills/long-video.

Caminho principal, sem editor:
  long.assemble      cut.json (common.cut) + assembly.py → base 4K com layouts (câmera, tela + PIP, deck, celular),
                    animações de apoio (animation.support, long.support), mix e entrega; legenda e capítulos
  long.talk    câmera fixa no fundo da sala: enquadramentos por recorte, troca de slide, quem passa na frente
  long.sync_screen offset entre a gravação de tela e a câmera pelo áudio (transcript/screen_sync.json)

Caminho opcional, para quem prefere acabar num editor com OTIO (DaVinci Resolve etc.):
  long.assemble <job> otio → build/cuts.json → long.build_otio (V1 câmera, V2 tela/PIP) → importar no editor →
  trimar → exportar o OTIO → long.timeline_words → long.words_to_srt / long.chapters.
  long.make_screen_sync (tela re-temporizada com o TC da câmera), long/render_pip.sh (tela + PIP para a V2),
  long.screen_activity e long/plan_cuts_template.py (o planejador de cortes antigo, por blocos KEEP) fazem parte dele.
"""
