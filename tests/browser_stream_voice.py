"""Flux WebRTC simulé, vrais graphes micro, VAD, interface et routeur de la borne."""
import os
import sys
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_interactive import demo, mock_realtime, speech
from browser_webkit import INPUTS, resume_if_needed


SIGNAL = """
  window.manualSpeech = true;
  window.captures = 0;
  window.commits = () => sent.filter(x => x.type === 'input_audio_buffer.commit').length;
  window.delta = (item_id,delta) => emit("conversation.item.input_audio_transcription.delta",{item_id,delta});
  window.done = (item_id,transcript) => emit("conversation.item.input_audio_transcription.completed",{item_id,transcript});
  window.ack = item_id => emit("input_audio_buffer.committed",{item_id});
  // Une phrase d'attente peut précéder la réponse : terminer les deux lectures.
  window.endAudio = async () => {
    for (let i = 0; i < 2; i++) {
      emit('output_audio_buffer.stopped',{response_id:'test'});
      await new Promise(done => setTimeout(done, 60));
    }
  };
  window.spoken = () => sent.filter(x => x.type === 'response.create').map(x => x.response.instructions);
  const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = async ({video,audio}) => {
    const stream = await capture({video});
    if (!audio) throw Error("Acquisition micro attendue");
    captures++;
    const ctx = window.sourceContext = new AudioContext();
    const dest = ctx.createMediaStreamDestination();
    stream.addTrack(dest.stream.getAudioTracks()[0]);
    window.sourceStream = stream;
    const gain = ctx.createGain();
    gain.gain.value = 0;
    gain.connect(dest);
    const osc = ctx.createOscillator();
    osc.connect(gain);
    osc.start();
    window.speak = async ms => {
      await ctx.resume();
      gain.gain.setValueAtTime(.09,ctx.currentTime);
      gain.gain.setValueAtTime(0,ctx.currentTime+ms/1000);
    };
    return stream;
  };
  document.addEventListener("touchend", () => window.sourceContext?.resume());
  document.addEventListener("click", () => window.sourceContext?.resume());
"""


def exercise(page, host, recovery=False):
    requests = []
    posts = []
    page.context.add_init_script(INPUTS)
    page.add_init_script(SIGNAL)
    page.add_locator_handler(page.locator("#resumeAudio"), resume_if_needed, no_wait_after=True)
    page.route("**/vendor/audio/rnnoise.wasm", lambda r: r.abort())  # Signal pur pour mesurer le seuil de repli
    page.on("request", lambda req: requests.append(req.post_data_json) if req.url.endswith("/v2/ask")
            else posts.append("audio") if "/v2/transcribe" in req.url else None)
    mock_realtime(page)
    page.goto(host + "/?voiceDebug=1")
    ui = page.locator

    def wait(signal, *, timeout):
        ok = page.evaluate("""async ([key, ms]) => {
          const deadline = performance.now() + ms;
          while (performance.now() < deadline) {
            if (key === "mic" ? micTrack.enabled : commits() === key) return true;
            await new Promise(done => setTimeout(done, 10));
          }
          return false;
        }""", [signal, timeout])
        assert ok, page.evaluate("[mic.dataset.phase,sourceContext.state,micTrack.enabled,commits(),sent.map(e => e.type)]")

    expect(ui("#webNotice")).to_contain_text("Realtime ✓", timeout=12000)
    page.evaluate("endAudio()")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    if page.evaluate("sourceContext.state !== 'running'"):
        ui("#webNotice").tap()
    page.wait_for_timeout(350)
    assert page.evaluate("!micTrack.enabled && commits() === 0")
    page.evaluate("turn('parasite','La pharmacie')")
    expect(ui("#checkRequest")).to_be_hidden()
    # La phrase complète est déjà connue mais la personne continue de parler.
    if recovery:
        # Un commit sans finale bascule sur le tampon de ce seul tour.
        # Le service de secours renvoie volontairement un autre lieu.
        page.route("**/v2/transcribe?**", lambda r: r.fulfill(json={
            "text": "Les toilettes" if len(posts) == 1 else "non"}))
        page.evaluate("speak(470)")
        wait("mic", timeout=2000)
        page.evaluate("delta('slow', 'La pharmacie')")
        wait(1, timeout=2300)
        page.evaluate("ack('slow')")
        expect(ui("#intentTitle")).to_contain_text("toilettes", timeout=5000)
        expect(ui("#gptLive")).to_be_hidden()
        page.evaluate("() => { done('slow','La pharmacie'); endAudio(); }")
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        expect(ui("#voiceClock")).to_be_hidden()
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        assert len(posts) == 1 and page.evaluate("!micTrack.enabled")
        # Une coupure pendant le refus ne vaut jamais acceptation.
        page.evaluate("speak(350)")
        wait("mic", timeout=1800)
        page.evaluate("channel.onerror()")
        expect(ui("#webNotice")).to_have_attribute("data-engine", "fallback")
        expect(ui("#guide")).to_be_hidden()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=5000)
        expect(ui("#webNotice")).to_have_attribute("data-engine", "live", timeout=8500)
        assert page.evaluate("captures === 1 && sourceStream.getTracks().every(t => t.readyState === 'live')")
        expect(ui("#guide")).to_be_hidden()
        return
    # Une transcription finale interrompue attend un choix explicite.
    page.evaluate("speak(490)")
    wait("mic", timeout=2200)
    wait(1, timeout=2100)
    # Une liaison lente : les demandes suivantes reçoivent un mot d'attente.
    page.wait_for_timeout(1000)
    page.evaluate("() => { ack('unfinished'); done('unfinished','La salle de prière ou la…'); }")
    expect(ui("#intentTitle")).to_contain_text("prière")
    page.evaluate("endAudio()")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("#voiceClock")).to_be_hidden()
    page.wait_for_timeout(3300)
    expect(ui("#guide")).to_be_hidden()
    ui("#checkNo").click()
    expect(ui("#checkRequest")).to_be_hidden()
    page.evaluate("endAudio()")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    page.evaluate("speak(1200)")
    wait("mic", timeout=2200)
    page.evaluate("""() => {
        const type = "conversation.item.input_audio_transcription.delta";
        emit(type, {item_id:"wrong",delta:42});
        emit(type, {item_id:"wrong",content_index:1,delta:"train"});
        const chunk = {item_id:"a",event_id:"part-1",delta:"Les "};
        emit(type,chunk); emit(type,chunk);
        delta("unfinished","autres"); delta("a","toilettes");
    }""")
    expect(ui("#capturedText")).to_have_text("Les toilettes")
    expect(ui("#gptLive")).to_be_visible()
    expect(ui("#capturedText")).to_have_attribute("aria-busy", "true")
    page.wait_for_timeout(400)
    assert page.evaluate("micTrack.enabled && commits() === 1")
    expect(ui("#checkRequest")).to_be_hidden()
    page.evaluate("delta('a','… no, la farmacia')")
    wait(2, timeout=2600)
    assert page.evaluate("!micTrack.enabled")
    # Dès la fin de la phrase, un mot d'attente comble le silence, une seule fois.
    page.wait_for_timeout(60)
    waiting = page.evaluate("spoken().at(-1)")
    assert "hôtesse qui réfléchit" in waiting, waiting
    count = page.evaluate("spoken().length")
    # La finale arrive avant la notification de commit.
    page.evaluate("""() => {
        done("retard","Les toilettes"); done("a","¿Dónde está la farmacia?");
        ack("a"); done("a","Les toilettes"); done("retard","Les toilettes");
    }""")
    expect(ui("#intentTitle")).to_contain_text("farmacia")
    # La réponse attend la fin de ce mot au lieu de le couper.
    assert page.evaluate("spoken().length") == count
    page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
    page.wait_for_function("n => spoken().length === n + 1 && spoken().at(-1).includes('farmacia')", arg=count)
    expect(ui("#capturedText")).to_have_text("¿Dónde está la farmacia?")
    expect(ui("#gptLive")).to_be_visible()
    assert ui("#capturedText").get_attribute("aria-busy") is None
    expect(ui("html")).to_have_attribute("lang", "es")
    assert page.evaluate("""sent.filter(e=>e.session?.audio?.input?.transcription)
        .at(-1).session.audio.input.transcription.languages.join() === 'es'""")
    expect(ui("#guide")).to_be_hidden()
    page.evaluate("endAudio()")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    # Un « sí » qui se transforme en « no » ne doit pas lancer le parcours.
    page.evaluate("speak(820)")
    wait("mic", timeout=1800)
    page.evaluate("delta('b','sí')")
    expect(ui("#confirmationTranscript")).to_have_text("sí")
    expect(ui("#confirmationTranscript")).to_be_visible()
    expect(ui("#capturedText")).to_have_text("¿Dónde está la farmacia?")
    page.wait_for_timeout(460)
    assert page.evaluate("commits() === 2")
    wait(3, timeout=2100)
    page.evaluate("() => { ack('b'); done('a','oui'); done('b','no'); }")
    expect(ui("#confirmationTranscript")).to_be_empty()
    expect(ui("#checkRequest")).to_be_hidden()
    expect(ui("#guide")).to_be_hidden()
    page.evaluate("endAudio()")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("html")).to_have_attribute("lang", "es")
    assert page.evaluate("""sent.filter(e=>e.session?.audio?.input?.transcription)
        .at(-1).session.audio.input.transcription.languages.join() === 'fr,en,ar,es'""")
    requests.clear()
    page.evaluate("speak(620)")
    wait("mic", timeout=1800)
    page.evaluate("delta('c','Les toilettes')")
    page.wait_for_timeout(140)
    page.evaluate("delta('c',' ?')")
    expect(ui("#capturedText")).to_have_text("Les toilettes ?")
    wait(4, timeout=2500)
    page.evaluate("() => { ack('c'); done('c','Les toilettes ?'); }")
    expect(ui("#intentTitle")).to_contain_text("toilettes")
    expect(ui("html")).to_have_attribute("lang", "fr")
    assert sum(req.get("preview") is True for req in requests) == 1, requests
    page.evaluate("endAudio()")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    page.evaluate("speak(225)")
    wait(5, timeout=2450)
    # Sur 4G, les premiers mots peuvent arriver juste avant le délai de repli.
    # La finale en cours ne doit pas provoquer une deuxième transcription.
    page.evaluate("""async () => {
        ack('d');
        const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
        await delay(1240); delta('d','ou');
        await delay(200); delta('d','i');
        await delay(220); done('d','oui');
    }""")
    expect(ui("#guide")).to_be_visible()
    # Pendant le guidage, une phrase sans demande reste sans effet visible.
    page.wait_for_timeout(500)
    page.evaluate("speak(700)")
    wait(6, timeout=3500)
    page.evaluate("() => { ack('e'); done('e','Il fait beau ce matin'); }")
    page.wait_for_timeout(700)
    expect(ui("#guide")).to_be_visible()
    expect(ui("#checkRequest")).to_be_hidden()
    expect(ui("#capturedText")).to_have_text("Les toilettes ?")
    assert page.evaluate("""captures === 1 && commits() === 6 &&
        sourceStream.getTracks().every(t => t.readyState === "live" && t.enabled)""")
    assert not posts, posts
    ui("#voiceMetrics").evaluate("el => el.open = true")
    expect(ui("#voiceMetrics")).to_contain_text("Fin détectée → texte final")
    expect(ui("#voiceMetrics")).to_contain_text("Calculs réutilisés 1")
    expect(ui("#voiceMetrics")).to_contain_text("premiers mots avant la fin de parole 3")
    expect(ui("#voiceMetrics")).to_contain_text("après 1")
    expect(ui("#voiceMetrics")).to_contain_text("textes définitifs 6")
    expect(ui("#voiceMetrics")).not_to_contain_text("toilettes")


def exercise_check(page, host):
    """Mode ?voiceTest=1 : la phrase lue est notée et ne lance aucune action."""
    asked = []
    page.context.add_init_script(INPUTS)
    page.add_init_script(SIGNAL)
    # Le son encore dans la ligne à retard doit partir avant la clôture du tour.
    page.add_init_script("""
      window.watchEnd = () => new MutationObserver((_, watch) => {
        if (document.querySelector('#mic').dataset.phase !== 'transcribing') return;
        watch.disconnect();
        const start = performance.now(), before = commits();
        const tick = () => commits() > before ? window.flush = [performance.now() - start, window.open]
          : (window.open = micTrack.enabled, setTimeout(tick, 5));
        tick();
      }).observe(document.querySelector('#mic'), {attributes: true, attributeFilter: ['data-phase']});
    """)
    page.add_locator_handler(page.locator("#resumeAudio"), resume_if_needed, no_wait_after=True)
    page.route("**/vendor/audio/rnnoise.wasm", lambda r: r.abort())
    page.on("request", lambda req: asked.append(req.post_data_json)
            if req.url.endswith("/v2/ask") and not req.post_data_json.get("preview") else None)
    mock_realtime(page)
    page.goto(host + "/?voiceTest=1")
    ui = page.locator
    expect(ui("#voiceCheck")).to_contain_text("Où sont les toilettes ?", timeout=12000)
    page.evaluate("endAudio()")
    for turn, (heard, mark) in enumerate((("Où sont les toilettes", "✓"), ("Je cherche la porte", "≈"))):
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=8000)
        page.wait_for_timeout(350)
        page.evaluate("() => { watchEnd(); speak(700); }")
        page.wait_for_function("n => commits() > n", arg=turn, timeout=5000)
        page.wait_for_function("() => window.flush")
        delay, opened = page.evaluate("window.flush")
        assert delay >= 220 and opened, (delay, opened)
        page.evaluate("([id, text]) => { flush = null; ack(id); done(id, text); }", [f"t{turn}", heard])
        expect(ui("#voiceCheck")).to_contain_text(mark + " Entendu : " + heard)
    expect(ui("#voiceCheck")).to_contain_text("(3/12)")
    expect(ui("#checkRequest")).to_be_hidden()
    expect(ui("#guide")).to_be_hidden()
    for _ in range(10):
        page.get_by_role("button", name="Passer").click()
    expect(ui("#voiceCheck")).to_contain_text("1/12 phrases exactes")
    assert not asked, asked
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


if __name__ == "__main__":
    engine = sys.argv[1] if len(sys.argv) > 1 else "chromium"
    options = ({"executable_path": os.getenv("RIHLA_WEBKIT")} if engine == "webkit" else
               {"executable_path": os.getenv("RIHLA_BROWSER"), "args": ["--disable-webgl"]})
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", RIHLA_PREVIEW_FOCUS="0", OPENAI_API_KEY=""), demo() as host, \
            sync_playwright() as p, patch.object(speech, "available", return_value=True), \
            getattr(p, engine).launch(**options) as browser:
        from services.main import app
        with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test"), \
                patch("services.terminal.api.social_options", return_value=None):
            for recovery in (False, True, None):
                page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                        has_touch=True, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                try:
                    exercise_check(page, host) if recovery is None else exercise(page, host, recovery)
                    if shot := os.getenv("RIHLA_SHOT"):
                        page.screenshot(path=shot)
                finally:
                    page.close()
                    assert not errors, errors
                print(engine, "OK", "contrôle du transcript" if recovery is None else "secours et reconnexion" if recovery else
                      "5 tours, un seul micro, correction, finale anticipée, guidage protégé", flush=True)
