import sys
from seq2 import guardar, analizar
from secuencias import SEQS

for s in SEQS:
    msgs = analizar(s)
    print(s['id'], len(msgs), 'mensajes,', sum(m['alt'] for m in msgs), 'alternativos')
    guardar(s)
