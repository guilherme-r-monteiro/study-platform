"""Trabalhador de transcrição para um computador com placa NVIDIA (roda fora da plataforma).

Pede à plataforma (pela rede Tailscale) a próxima gravação da fila, baixa o áudio para uma pasta temporária,
transcreve com faster-whisper na GPU e devolve os segmentos. Repete até a fila acabar. Nada fica salvo aqui
além do modelo baixado.

    python transcritor_gpu.py [--servidor http://pscpp] [--modelo large-v3-turbo] [--cpu]
"""
import argparse, glob, json, os, site, socket, sys, tempfile, time, urllib.request


def dlls_nvidia():
    # cuBLAS/cuDNN instalados por pip (nvidia-cublas-cu12, nvidia-cudnn-cu12) precisam estar no caminho de DLLs
    for base in site.getsitepackages() + [site.getusersitepackages()]:
        for d in glob.glob(os.path.join(base, "nvidia", "*", "bin")):
            os.add_dll_directory(d)
            os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]


def pedir(url, dados=None, tempo=60):
    req = urllib.request.Request(url, data=json.dumps(dados).encode() if dados is not None else None,
                                 headers={"Content-Type": "application/json"} if dados is not None else {})
    with urllib.request.urlopen(req, timeout=tempo) as r:
        return json.load(r)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--servidor", default="http://pscpp")
    p.add_argument("--modelo", default="large-v3-turbo")
    p.add_argument("--cpu", action="store_true", help="sem GPU (teste)")
    p.add_argument("--limite", type=int, default=0, help="para depois de N gravações (teste)")
    p.add_argument("--threads", type=int, default=0, help="núcleos na CPU (0 = todos)")
    p.add_argument("--continuo", action="store_true", help="com a fila vazia, espera 30 min e volta a pedir")
    a = p.parse_args()
    if os.name == "nt" and not a.cpu:
        dlls_nvidia()
    try:  # usa os certificados do Windows (antivírus que inspeciona HTTPS quebra o download do modelo)
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass
    from faster_whisper import WhisperModel
    disp, tipo = ("cpu", "int8") if a.cpu else ("cuda", "float16")
    print(f"carregando {a.modelo} em {disp}…", flush=True)
    whisper = WhisperModel(a.modelo, device=disp, compute_type=tipo, cpu_threads=a.threads or os.cpu_count() or 4)
    feixe = 1 if a.cpu else 5   # na CPU, uma passada só (como o transcritor local)
    quem = socket.gethostname()
    tmp = tempfile.mkdtemp(prefix="pscpp_")
    feitas, horas, t_ini = 0, 0.0, time.monotonic()
    while not a.limite or feitas < a.limite:
        try:
            g = pedir(f"{a.servidor}/api/transcricao/remota/proxima?quem={quem}")
        except Exception as e:
            print("servidor indisponível:", e, "- tento de novo em 60 s", flush=True)
            time.sleep(60)
            continue
        if g.get("fim"):
            if a.continuo:
                time.sleep(1800)
                continue
            print(f"fila vazia. {feitas} gravações, {horas:.1f} h de áudio em {(time.monotonic() - t_ini) / 3600:.1f} h.")
            return
        arq = os.path.join(tmp, f"{g['gid']}.m4a")
        try:
            urllib.request.urlretrieve(f"{a.servidor}/api/gravacoes/{g['gid']}/audio", arq)
            t0 = time.monotonic()
            segs, info = whisper.transcribe(arq, language="pt", vad_filter=True, beam_size=feixe)
            lista = [[round(s.start, 2), round(s.end, 2), s.text.strip()] for s in segs]
            gasto = time.monotonic() - t0
            pedir(f"{a.servidor}/api/transcricao/remota/{g['gid']}",
                  {"modelo": a.modelo, "idioma": info.language, "segmentos": lista, "segundos": gasto}, tempo=120)
            feitas += 1
            horas += (info.duration or 0) / 3600
            print(f"{g['nome']}: {info.duration / 60:.0f} min em {gasto / 60:.1f} min · faltam {g['restantes'] - 1}",
                  flush=True)
        except Exception as e:
            print("falha em", g.get("nome"), "-", e, flush=True)
            time.sleep(5)
        finally:
            if os.path.exists(arq):
                os.remove(arq)


if __name__ == "__main__":
    main()
