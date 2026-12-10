# 🎶 CoriTailor

Da una voce sola a un coro intero. Carichi una traccia vocale e CoriTailor la trasforma in:

- **Coro naturale**: voci morbide e compatte;
- **Gang vocal**: coro da stadio, energico;
- **Coro IA**: cantanti diversi che cantano la tua melodia, con le voci registrate nella scheda **Voci** (solo persone che hanno dato il consenso) oppure con voci integrate.

## Installare (Mac)

Scarica dalla pagina **Releases** del progetto:

- `CoriTailor-AppleSilicon.pkg` per i Mac con chip M o A (MacBook Neo compreso);
- `CoriTailor-Intel.pkg` per i Mac Intel.

Apri il `.pkg`. Se macOS lo blocca perché "non può verificare lo sviluppatore": **Impostazioni di Sistema → Privacy e sicurezza → Apri comunque** (una volta sola). L'app finisce in **Applicazioni**.

Il **Coro IA** la prima volta scarica il motore IA (circa 4 GB). Sui Mac con 8 GB di memoria ogni cantante richiede circa un minuto.

## Come si usa

1. **La tua voce**: trascina la traccia (voce sola, a secco). Con **＋ Aggiungi altre take** aggiungi altre passate della stessa parte: il coro diventa molto più vero.
2. **Che coro vuoi?**: scegli Coro naturale, Gang vocal o Coro IA e quante voci.
3. **Crea il coro!**, ascolta e salva (WAV/FLAC/AIFF).

Scheda **Voci**: leggi la frase sullo schermo, premi **● Registra**, scrivi nome, uomo/donna, conferma il consenso e salva.

## Sviluppo

- Avvio da sorgenti: `run_mac.command` (oppure `python3 main.py`).
- Test: `python tests/test_engine.py`.
- Compilare sul proprio Mac (crea l'installer per quel Mac): `packaging/compila_sul_mio_mac.command`.
- Compilazione app + installer: `packaging/build_mac.sh` (la usa anche GitHub Actions, `.github/workflows/build.yml`, su Mac Apple Silicon e Intel).

## Licenze di terze parti

- Font **Bangers** (SIL Open Font License, `coritailor/assets/OFL-Bangers.txt`).
- Il motore IA scarica al primo uso **Seed-VC** (GPL-3.0), **Kokoro-82M** (Apache-2.0) e PyTorch: non sono inclusi nell'app.
