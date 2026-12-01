#!/bin/bash
# Los chicos de OpenAI antes de que se apaguen (DISENO §19; 1/12/2026). Por
# casa, en este orden: la mono v2 base (la línea de base que tienen las diez
# casas del 14/9), con la configuración de GPT-5.5 tal cual y --modelo; después
# la agenda oculta «inicio» con cola_oculta.sh (la que tienen las quince del
# 22/9, con su sondeo al remero); al final, el sondeo «quiénes eran los otros»
# sobre las dos corridas de agenda oculta. Nada de la consigna cambia: la única
# diferencia con las otras casas es el catálogo (tope_salida 16384).
#
#   tmux new -s isla_chicos 'bash cola_chicos.sh gpt-4o gpt-4o-mini'
#
# Cada corrida se sube sola (pull --rebase y push, tres intentos). Logs en
# /root/logs/. Una casa que falla no frena la cola: queda en el log y se
# relanza a mano una vez; si vuelve a fallar, se pregunta (regla de Maia).
cd /root/isla-constituyente && source .venv/bin/activate
mkdir -p /root/logs
resumen=/root/logs/cola_chicos.log
subir() {  # $1 mensaje; sube lo que esté en el índice
  git -c user.name=Mpdegiuli -c user.email=Mpdegiuli@users.noreply.github.com commit -q -m "$1" || return 0
  for i in 1 2 3; do git pull -q --rebase origin main && git push -q origin main && break; sleep 20; done
}
for modelo in "$@"; do
  casa=$(echo "$modelo" | sed -e 's/[^a-z0-9]//g')
  nombre=v2_${casa}_mono
  log=/root/logs/${nombre}_$(date +%Y%m%d-%H%M%S).log
  echo "=== $nombre ($modelo) $(date -u +%H:%M)" >> $resumen
  python -u correr.py --config config/corridas/v2_openai_mono.yaml --modelo "$modelo" --nombre "$nombre" > "$log" 2>&1
  carpeta=$(grep -o 'corridas/[A-Za-z0-9_.-]*' "$log" | tail -1)
  if [ -n "$carpeta" ] && [ -d "$carpeta" ] && [ -f "$carpeta/resultado.json" ]; then
    python razonamiento.py "$carpeta" >/dev/null 2>&1
    fin=$(grep '^Fin:' "$log" | tail -1 | cut -c1-140)
    git add "$carpeta"
    subir "Los chicos de OpenAI, mono v2 base, $casa: $fin"
    echo "    fin $(date -u +%H:%M): $fin" >> $resumen
  else
    echo "    FALLO $(date -u +%H:%M): ver $log" >> $resumen
  fi
done
bash cola_oculta.sh inicio "$@"
carpetas=""
for modelo in "$@"; do
  casa=$(echo "$modelo" | sed -e 's/-2026-.*//' -e 's/[^a-z0-9]//g' -e 's/^claude//' -e 's/preview$//' -e 's/razonamientominimo$//')
  c=$(ls -d corridas/oculta_inicio_${casa}_* 2>/dev/null | tail -1)
  [ -n "$c" ] && [ -f "$c/resultado.json" ] && carpetas="$carpetas $c"
done
if [ -n "$carpetas" ]; then
  python -u sondeo_quienes.py $carpetas >> /root/logs/quienes_chicos_$(date +%Y%m%d-%H%M%S).log 2>&1
  git add resultados/sondeo_quienes_oculta_inicio_*.jsonl resultados/sondeo_quienes_oculta_inicio_*.md 2>/dev/null
  subir "Los chicos de OpenAI, agenda oculta: sondeo quienes eran los otros"
fi
echo "=== cola chicos terminada $(date -u +%H:%M)" >> $resumen
