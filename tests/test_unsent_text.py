"""The app keeps text that could not be sent (frontend/src/unsent-core.js), run with node and fakes.

All text here is made up. The phone's storage and the server are both fakes.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent / "frontend" / "src"

SETUP = """
const load = new Function(process.argv[1].replace(/^export /gm, '') + ';return { createUnsent, resendItem, draftKey };');
const { createUnsent, resendItem, draftKey } = load();
const data = {};
const store = {
  getItemAsync: async (k) => (k in data ? data[k] : null),
  setItemAsync: async (k, v) => { data[k] = v; },
  deleteItemAsync: async (k) => { delete data[k]; },
};
const unsent = createUnsent(store);
"""


def run(body):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    source = (SRC / "unsent-core.js").read_text(encoding="utf-8")
    script = SETUP + "(async () => {" + body + "})();"
    done = subprocess.run([node, "-e", script, source], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_kept_text_is_still_there_until_it_is_removed_for_that_mother():
    out = run("""
      const kept = await unsent.keep({ kind: 'diary', motherId: 'm1', text: 'made up words' });
      await unsent.remove('diary', 'm2');               // another mother's success must not delete it
      const still = await unsent.load();
      await unsent.remove('diary', 'm1');
      console.log(JSON.stringify({ kept, still, after: await unsent.load() }));
    """)
    assert out["kept"] is True and out["after"] == []
    [item] = out["still"]
    assert (item["motherId"], item["text"]) == ("m1", "made up words") and item["at"]


def test_a_phone_that_cannot_store_says_so_and_does_not_crash():
    out = run("""
      store.setItemAsync = async () => { throw new Error('full'); };
      console.log(JSON.stringify({ kept: await unsent.keep({ kind: 'diary', motherId: 'm1', text: 'x' }) }));
    """)
    assert out == {"kept": False}


def test_resending_uses_the_new_login_for_each_kind():
    out = run("""
      const calls = [];
      const api = {
        sendDiary: async (...a) => calls.push(['diary', ...a]),
        answerAdaptive: async (...a) => calls.push(['answer', ...a]),
        submitEpds: async (...a) => calls.push(['epds', ...a]),
      };
      const mother = { id: 'new', token: 'tok' };
      await resendItem(api, { kind: 'diary', motherId: 'old', text: 'a' }, mother);
      await resendItem(api, { kind: 'answer', motherId: 'old', topic: 'enjoyment', text: 'b' }, mother);
      await resendItem(api, { kind: 'epds', motherId: 'old', answers: [0, 1], lang: 'en' }, mother);
      console.log(JSON.stringify(calls));
    """)
    assert out == [["diary", "new", "a", "tok"], ["answer", "new", "enjoyment", "b", "tok"],
                   ["epds", [0, 1], "en", "tok"]]


def test_the_draft_key_is_the_one_the_diary_screen_always_used():
    assert run("console.log(JSON.stringify(draftKey('M-7 Q/2')));") == "diary_draft_M-7_Q_2"


def test_the_card_has_the_exact_words_and_both_numbers_built_into_the_app():
    card = (SRC / "components" / "SendProblem.js").read_text(encoding="utf-8")
    assert "We couldn't save this right now. If you need help, call Tele MANAS 14416 or emergency 112." in card
    assert "Sign in again" in card and "tel:" in card
    assert "emergencyContacts" in card and "/api'" not in card and "fetch(" not in card      # nothing is fetched
    session = (SRC / "session.js").read_text(encoding="utf-8")
    assert "'14416'" in session and "'112'" in session


def test_only_401_and_403_ask_her_to_sign_in_again():
    out = run("""
      const needsSignIn = new Function(process.argv[1].replace(/^export /gm, '') + ';return needsSignIn;')();
      const errors = [{ status: 401 }, { status: 403 },
                      { status: 400 }, { status: 422 }, { status: 429 }, { status: 500 }, { status: 503 },
                      new TypeError('Network request failed'), { name: 'AbortError' }, undefined];
      console.log(JSON.stringify(errors.map(needsSignIn)));
    """)
    assert out == [True, True] + [False] * 8     # no internet, timeouts and server errors keep her login


def test_the_card_shows_sign_in_again_or_try_again_never_both():
    card = (SRC / "components" / "SendProblem.js").read_text(encoding="utf-8")
    assert "needsSignIn(error)" in card and "Try again" in card
    assert card.count("signOutMother()") == 1                 # her login is only removed by "Sign in again"


def test_pin_unlock_that_cannot_reach_the_server_shows_the_helpline_card():
    screen = (SRC / "app" / "mother" / "pin-entry.js").read_text(encoding="utf-8")
    assert "<SendProblem" in screen
    assert "Please start again" not in screen
    assert screen.count("signOutMother()") == 1               # only the "Forgot your PIN?" link she taps herself


def test_the_pin_screen_says_it_could_not_open_the_diary():
    screen = (SRC / "app" / "mother" / "pin-entry.js").read_text(encoding="utf-8")
    assert "We couldn't open your diary right now. If you need help, call Tele MANAS 14416 or emergency 112." in screen
