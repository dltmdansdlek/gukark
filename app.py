from __future__ import annotations

import base64
import html
import io
import json
import wave
from typing import Any

import numpy as np
import streamlit as st
import streamlit.components.v1 as components


TITLE = "덩덕쿵덕! 나만의 장단 연구소"
BASE_PATTERN = ["덩", "·", "·", "덩", "·", "덕", "쿵", "덕", "·"]
SYMBOLS = ("덩", "쿵", "덕", "·")
STEPS = (
    "기본 장단 익히기",
    "장단 소리 탐색하기",
    "나만의 장단 만들기",
    "비교하고 수정하기",
    "나의 작품 완성하기",
)

SOUND_INFO = {
    "덩": ("장구의 양쪽을 함께 치는 소리", "양손으로 양쪽 무릎을 동시에 쳐요", "#963f32"),
    "쿵": ("장구의 궁편을 치는 소리", "왼손으로 왼쪽 무릎을 쳐요", "#287a70"),
    "덕": ("장구의 채편을 치는 소리", "오른손으로 오른쪽 무릎을 쳐요", "#c18a19"),
    "·": ("새로운 타격을 하지 않아요", "무릎을 치지 않고 기다려요", "#747474"),
}

SELF_CHECK = (
    "세마치장단의 3박 구조를 지켰어요.",
    "원하는 느낌을 생각하며 장단을 만들었어요.",
    "기본 장단과 내가 만든 장단을 비교했어요.",
    "비교한 내용을 바탕으로 장단을 다시 생각해 보았어요.",
    "내가 만든 장단을 몸으로 표현할 수 있어요.",
)


def small_beat_interval(bpm: int | float) -> float:
    """Return one of the three small-beat durations in a large beat."""
    if not 60 <= bpm <= 120:
        raise ValueError("빠르기는 60~120 BPM이어야 합니다.")
    return 60 / bpm / 3


def make_practice_wav(symbol: str, sample_rate: int = 22050) -> bytes:
    """Synthesize a short practice timbre; these are not recordings of janggu."""
    if symbol not in SYMBOLS:
        raise ValueError(f"알 수 없는 소리 기호: {symbol}")
    duration = 0.30 if symbol != "덕" else 0.16
    time = np.arange(int(sample_rate * duration), dtype=np.float64) / sample_rate

    def bass() -> np.ndarray:
        return 0.78 * np.sin(2 * np.pi * 135 * time) * np.exp(-time * 13)

    def sharp() -> np.ndarray:
        return (
            0.72
            * (np.sin(2 * np.pi * 920 * time) + 0.28 * np.sin(2 * np.pi * 1450 * time))
            * np.exp(-time * 31)
        )

    samples = {
        "쿵": bass(),
        "덕": sharp(),
        "덩": (bass() + sharp()) * 0.55,
        "·": np.zeros_like(time),
    }[symbol]
    samples = np.clip(samples, -1, 1)
    pcm = (samples * 32767).astype("<i2")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return output.getvalue()


@st.cache_data(show_spinner=False)
def encoded_samples() -> dict[str, str]:
    return {
        symbol: base64.b64encode(make_practice_wav(symbol)).decode("ascii")
        for symbol in SYMBOLS
    }


def changed_positions(pattern: list[str]) -> list[int]:
    return [index for index, (base, made) in enumerate(zip(BASE_PATTERN, pattern)) if base != made]


def initialize_state() -> None:
    defaults: dict[str, Any] = {
        "step": 0,
        "base_pattern": BASE_PATTERN.copy(),
        "student_pattern": BASE_PATTERN.copy(),
        "selected_cell": None,
        "undo_stack": [],
        "redo_stack": [],
        "feeling": "신나는 느낌",
        "custom_feeling": "",
        "bpm": 90,
        "title": "",
        "reflection_1": "",
        "reflection_2": "",
        "reflection_3": "",
        "reflection_4": "",
        "creation_reason": "",
        "sound_choice": "덩",
        "self_check": {item: False for item in SELF_CHECK},
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def pattern_grid(pattern: list[str], *, editable: bool, label: str, changed: list[int] | None = None) -> None:
    st.markdown(f"#### {label}")
    changed = changed or []
    beat_columns = st.columns(3)
    for beat in range(3):
        with beat_columns[beat]:
            st.markdown(f"<div class='beat-label'>큰 박 {beat + 1}</div>", unsafe_allow_html=True)
            small_columns = st.columns(3)
            for subbeat in range(3):
                index = beat * 3 + subbeat
                with small_columns[subbeat]:
                    suffix = " · 변경" if index in changed else ""
                    if editable:
                        is_selected = st.session_state.selected_cell == index
                        prefix = "선택 중 · " if is_selected else ""
                        if st.button(
                            f"{prefix}{pattern[index]}{suffix}\n{index + 1}",
                            key=f"cell_{index}",
                            use_container_width=True,
                            type="primary" if is_selected else "secondary",
                        ):
                            st.session_state.selected_cell = index
                            st.rerun()
                    else:
                        st.markdown(
                            f"<div class='pattern-cell {'changed' if index in changed else ''}'>"
                            f"<span>{html.escape(pattern[index])}</span>"
                            f"<small>{index + 1}{' · 변경' if index in changed else ''}</small></div>",
                            unsafe_allow_html=True,
                        )


def playback_component(
    pattern: list[str],
    *,
    bpm: int,
    mode: str = "single",
    second_pattern: list[str] | None = None,
    label: str = "장단",
) -> None:
    """Render a self-contained browser audio engine and synchronized beat display."""
    payload = {
        "pattern": pattern,
        "second": second_pattern,
        "bpm": bpm,
        "mode": mode,
        "label": label,
        "samples": encoded_samples(),
    }
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    page = r"""
<!doctype html><html lang="ko"><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;background:#fbf6e8;color:#35291f;font-family:Arial,sans-serif}
.wrap{border:1px solid #d6c6a6;border-radius:14px;padding:12px;background:#fffdf6}
.head{font-size:17px;font-weight:700;margin:0 0 10px}.grid{display:grid;grid-template-columns:repeat(9,minmax(0,1fr));gap:5px}
.cell{min-height:54px;border:2px solid #c9b99a;border-radius:9px;background:#f8f0de;display:flex;flex-direction:column;justify-content:center;align-items:center;font-size:20px;font-weight:700}
.cell:nth-child(3n+1){border-left-width:4px}.cell:nth-child(3n){border-right-width:4px}
.cell.active{outline:4px solid #bd8717;background:#f7d980;transform:translateY(-2px)}
.controls{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
button{font-size:15px;font-weight:700;padding:10px 13px;border:0;border-radius:9px;background:#963f32;color:white;cursor:pointer}
button.alt{background:#287a70}button.stop{background:#62574a}
.note{margin:9px 0 0;font-size:13px;color:#62574a;min-height:18px}
@media(max-width:520px){.wrap{padding:8px}.grid{gap:3px}.cell{min-height:44px;font-size:17px}.controls{gap:6px}button{font-size:13px;padding:9px}}
</style><div class="wrap"><div class="head" id="heading"></div><div class="grid" id="grid"></div><div class="controls" id="controls"></div><div class="note" id="status">재생 버튼을 눌러 장단을 들어 보세요.</div></div>
<script>
const p=__PAYLOAD__;
const grid=document.getElementById("grid"), controls=document.getElementById("controls");
document.getElementById("heading").textContent=p.label+" · "+p.bpm+" BPM";
const cells=[];
for(let i=0;i<9;i++){const c=document.createElement("div");c.className="cell";c.innerHTML="<span></span><small>"+(i+1)+"</small>";c.querySelector("span").textContent=p.pattern[i];grid.appendChild(c);cells.push(c)}
const status=document.getElementById("status");
let context=null,buffers={},playing=false,raf=0,timer=0,activeStart=0,interval=60/p.bpm/3,normalInterval=60/p.bpm/3,isComparisonRun=false,activePattern=p.pattern,whichForDisplay="main",runId=0;
function button(text,fn,cls=""){const b=document.createElement("button");b.textContent=text;if(cls)b.className=cls;b.onclick=fn;controls.appendChild(b)}
function b64bytes(s){const raw=atob(s),a=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)a[i]=raw.charCodeAt(i);return a.buffer}
async function loadAudio(){if(!context)context=new(window.AudioContext||window.webkitAudioContext)();await context.resume();for(const k of ["덩","쿵","덕"]){if(!buffers[k])buffers[k]=await context.decodeAudioData(b64bytes(p.samples[k]))}}
function stop(){runId++;playing=false;isComparisonRun=false;clearInterval(timer);cancelAnimationFrame(raf);if(context){context.close();context=null}buffers={};cells.forEach(c=>c.classList.remove("active"));status.textContent="재생을 멈췄어요."}
function highlight(){if(!playing||!context)return;const beat=Math.floor((context.currentTime-activeStart)/interval);let position=beat%9;if(isComparisonRun&&p.second){const segment=19;if(beat%segment>=18){cells.forEach(c=>c.classList.remove("active"));raf=requestAnimationFrame(highlight);return}if(beat%segment>=9){activePattern=p.second;position=(beat%segment)-9}else{activePattern=p.pattern;position=beat%segment}}
else if(whichForDisplay==="second"){activePattern=p.second}
if(cells[0].querySelector("span").textContent!==activePattern[0])cells[0].querySelector("span").textContent=activePattern[0];
for(let i=1;i<9;i++)cells[i].querySelector("span").textContent=activePattern[i];
cells.forEach((c,i)=>c.classList.toggle("active",i===position));raf=requestAnimationFrame(highlight)}
function start(which="main",repeat=1,forever=false,comparison=false,slow=false){
stop();const thisRun=runId;whichForDisplay=which;isComparisonRun=comparison;activePattern=which==="second"?p.second:(which.startsWith("symbol:")?[which.slice(7),..."········".split("")]:p.pattern);if(which.startsWith("symbol:"))cells[0].querySelector("span").textContent=which.slice(7);interval=slow?normalInterval*1.35:normalInterval;loadAudio().then(()=>{if(thisRun!==runId)return;playing=true;activeStart=context.currentTime+0.07;let n=0,nextAt=activeStart;
const scheduleSet=(arr)=>{for(let i=0;i<9;i++){const symbol=arr[i],when=nextAt+i*interval;if(symbol!=="·"){const source=context.createBufferSource();source.buffer=buffers[symbol];const gain=context.createGain();gain.gain.value=0.65;source.connect(gain);gain.connect(context.destination);source.start(when)}}nextAt+=9*interval};
const tick=()=>{const horizon=context.currentTime+0.12;if(comparison){while(nextAt<horizon){scheduleSet(p.pattern);scheduleSet(p.pattern);nextAt+=1; scheduleSet(p.second);scheduleSet(p.second);comparison=false;}}else{while(nextAt<horizon&&(forever||n<repeat)){const selected=which.startsWith("symbol:")?[which.slice(7),..."········".split("")]:null;scheduleSet(which==="second"?p.second:(selected||p.pattern));n++}if(!forever&&n>=repeat&&context.currentTime>nextAt+0.03){stop();status.textContent="연주가 끝났어요. 다시 들어 볼까요?";return}}};
if(comparison){nextAt=activeStart;let phase=0;const compareTick=()=>{const horizon=context.currentTime+0.12;while(nextAt<horizon&&phase<5){if(phase<2){scheduleSet(p.pattern)}else if(phase===2){nextAt+=1}else{scheduleSet(p.second)}phase++}if(phase>=5&&context.currentTime>nextAt+0.1){stop();status.textContent="두 장단을 모두 들었어요.";return}timer=setTimeout(compareTick,25)};compareTick()}
else {tick();timer=setInterval(tick,25)}
raf=requestAnimationFrame(highlight);status.textContent=forever?"계속 반복하고 있어요.":comparison?"기본 두 번 → 1초 기다림 → 내가 만든 장단 두 번":(repeat===1?"재생 중이에요.":repeat+"번 반복 재생 중이에요.");}).catch(()=>{if(thisRun===runId)status.textContent="소리를 시작할 수 없어요. 재생 버튼을 다시 눌러 주세요."})
}
if(p.mode==="compare"){
button("기본 장단 듣기",()=>start("main",1,false,false));
button("내 장단 듣기",()=>start("second",1,false,false),"alt");
button("두 장단 이어 듣기",()=>start("main",1,false,true));
button("반복 듣기",()=>start("main",3,false,false),"alt");
}else if(p.mode==="singleSound"){
for(const symbol of ["덩","쿵","덕","·"])button(symbol+" 소리 듣기",()=>start("symbol:"+symbol,1),"alt");
button("재생 정지",stop,"stop");
}else{
button(p.label==="내 장단"?"내가 만든 장단 듣기":(p.label==="최종 장단"?"최종 장단 듣기":"기본 장단 듣기"),()=>start("main",1),"alt");
button("반복 듣기 (3번)",()=>start("main",3,false),"alt");
button("계속 반복 듣기",()=>start("main",1,true),"alt");
if(p.mode==="slow")button("느리게 듣기",()=>start("main",1,false,false,true),"alt");
button("재생 정지",stop,"stop");
}
</script></html>
"""
    page = page.replace("__PAYLOAD__", data)
    components.html(page, height=235, scrolling=False)


def render_header() -> None:
    st.markdown(
        """
        <style>
        .stApp{background:#f7f1e4;color:#35291f}
        [data-testid="stSidebar"]{display:none}
        .block-container{max-width:1120px;padding-top:1.4rem;padding-bottom:2rem}
        h1,h2,h3{color:#74392f}
        .hero{background:#fffaf0;border:2px solid #d7c49b;border-radius:20px;padding:24px;margin:12px 0}
        .beat-label{text-align:center;background:#e7d6b3;border-radius:8px;padding:6px;font-weight:700;margin-bottom:8px}
        .pattern-cell{height:78px;border:2px solid #bcae91;border-radius:10px;background:#fffdf6;display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:25px;font-weight:700;margin-bottom:8px}
        .pattern-cell small{font-size:12px;font-weight:500}.pattern-cell.changed{border:3px solid #b77617;background:#fff3cf}
        div[data-testid="stButton"] button{min-height:48px;font-weight:700;border-radius:10px}
        div[data-testid="stButton"] button[kind="primary"]{background:#963f32;border-color:#963f32}
        .step-card{background:#fffaf0;border:1px solid #d7c49b;border-radius:14px;padding:16px}
        .footer-note{font-size:13px;color:#62574a;border-top:1px solid #d7c49b;padding-top:12px}
        @media(max-width:640px){.block-container{padding-left:0.7rem;padding-right:0.7rem}.pattern-cell{height:66px;font-size:21px}}
        </style>
        """,
        unsafe_allow_html=True,
    )


def show_progress() -> None:
    step = st.session_state.step
    if step == 0:
        return
    st.caption(f"학습 단계 {step}/5 · {STEPS[step - 1]}")
    st.progress(step / len(STEPS))
    st.markdown("　　".join(f"{'🔸' if i == step else '▫️'} {name}" for i, name in enumerate(STEPS, 1)))


def render_intro() -> None:
    st.markdown(
        f"""
        <div class="hero">
        <h1>{TITLE}</h1>
        <h3>세마치장단을 듣고 나만의 장단을 만들어 보아요!</h3>
        <p>여러분은 오늘 장단을 만드는 국악 연구원입니다. 여러 가지 소리를 탐색하고 자신만의 장단을 만들어 보세요!</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("### 오늘의 학습 순서")
    for number, name in enumerate(STEPS, 1):
        st.markdown(f"**{number}. {name}**")
    st.info("약 15분 동안 듣고, 만들고, 비교해요. 이름이나 개인정보는 입력하지 않아요.")
    if st.button("장단 연구 시작하기", type="primary", use_container_width=True):
        st.session_state.step = 1
        st.rerun()


def render_basics() -> None:
    st.subheader("1단계 · 기본 장단 익히기")
    st.markdown(
        "세마치장단은 큰 박 3개로 이루어져 있어요. 큰 박 하나는 작은 박 3개로 나뉘어, "
        "모두 9개의 작은 박이 됩니다. **·은 새로 치지 않고 기다리는 칸**이에요."
    )
    st.info("기본 장단을 들어 보세요. 소리가 나는 칸을 눈으로 따라가며 입으로 장단을 읽어 보세요.")
    pattern_grid(BASE_PATTERN, editable=False, label="기본 세마치장단")
    playback_component(BASE_PATTERN, bpm=st.session_state.bpm, mode="slow", label="기본 장단")
    speed_controls()


def speed_controls() -> None:
    st.session_state.bpm = st.slider(
        "빠르기 (큰 박 BPM)", min_value=60, max_value=120, value=st.session_state.bpm, step=1,
        help="작은 박 한 칸의 간격은 60 ÷ BPM ÷ 3초예요.",
        key="bpm_slider",
    )
    st.caption(f"현재 작은 박 간격: {small_beat_interval(st.session_state.bpm):.3f}초 · 기본 빠르기 90 BPM")


def render_sound_exploration() -> None:
    st.subheader("2단계 · 장단 소리 탐색하기")
    st.info("각각의 소리를 눌러 들어 보세요. 어떤 소리가 낮고 어떤 소리가 날카로운지 비교해 보세요.")
    st.warning("아래 소리는 실제 장구 녹음이 아니라, 장구의 타격 차이를 나타내는 연습용 소리예요.")
    cols = st.columns(4)
    for col, symbol in zip(cols, SYMBOLS):
        description, body, color = SOUND_INFO[symbol]
        with col:
            st.markdown(
                f"<div class='step-card' style='border-top:6px solid {color};min-height:140px'>"
                f"<h2 style='margin:0'>{symbol}</h2><b>{description}</b><br><small>{body}</small></div>",
                unsafe_allow_html=True,
            )
    st.markdown("### 소리 버튼을 눌러 들어 보기")
    playback_component(["덩"] + ["·"] * 8, bpm=st.session_state.bpm, mode="singleSound", label="소리 탐색")
    speed_controls()


def add_edit(symbol: str) -> None:
    selected = st.session_state.selected_cell
    if selected is None:
        st.session_state.edit_message = "먼저 바꾸고 싶은 칸을 선택해 주세요!"
        return
    if selected == 0:
        st.session_state.edit_message = "첫 번째 칸은 덩으로 시작해요!"
        return
    before = st.session_state.student_pattern.copy()
    if before[selected] == symbol:
        st.session_state.edit_message = "이 칸은 이미 그 소리예요. 다른 소리를 골라 볼까요?"
        return
    st.session_state.undo_stack.append(before)
    st.session_state.redo_stack.clear()
    after = before.copy()
    after[selected] = symbol
    st.session_state.student_pattern = after
    st.session_state.edit_message = f"{selected + 1}번째 칸을 {symbol}로 바꾸었어요."


def render_editor() -> None:
    st.subheader("3단계 · 나만의 장단 만들기")
    st.info("3박 3소박 구조를 지키고, 기본 장단과 다른 곳을 한 칸 이상 만들어 보세요.")
    st.warning("이번 창작 활동의 조건으로 첫 번째 칸은 덩으로 고정해요. 나머지 칸은 자유롭게 바꿀 수 있어요.")
    feelings = ("신나는 느낌", "경쾌한 느낌", "차분한 느낌", "힘찬 느낌", "나만의 느낌")
    st.radio("어떤 느낌을 표현하고 싶나요?", feelings, key="feeling", horizontal=True)
    if st.session_state.feeling == "나만의 느낌":
        st.text_input("내가 표현하고 싶은 느낌", key="custom_feeling", max_chars=80)
    pattern_grid(st.session_state.student_pattern, editable=True, label="내 장단 · 바꿀 칸을 눌러 선택")
    count = len(changed_positions(st.session_state.student_pattern))
    st.metric("기본 장단에서 바뀐 칸", f"{count}칸")
    if st.session_state.get("edit_message"):
        st.caption(st.session_state.edit_message)
    sound_cols = st.columns(4)
    for col, symbol in zip(sound_cols, SYMBOLS):
        with col:
            if st.button(f"{symbol} 선택", key=f"edit_{symbol}", use_container_width=True):
                add_edit(symbol)
                st.rerun()
    action_cols = st.columns(3)
    with action_cols[0]:
        if st.button("한 단계 되돌리기", disabled=not st.session_state.undo_stack, use_container_width=True):
            st.session_state.redo_stack.append(st.session_state.student_pattern.copy())
            st.session_state.student_pattern = st.session_state.undo_stack.pop()
            st.rerun()
    with action_cols[1]:
        if st.button("다시 실행하기", disabled=not st.session_state.redo_stack, use_container_width=True):
            st.session_state.undo_stack.append(st.session_state.student_pattern.copy())
            st.session_state.student_pattern = st.session_state.redo_stack.pop()
            st.rerun()
    with action_cols[2]:
        if st.button("기본 장단으로 돌아가기", use_container_width=True):
            if st.session_state.student_pattern != BASE_PATTERN:
                st.session_state.undo_stack.append(st.session_state.student_pattern.copy())
                st.session_state.redo_stack.clear()
                st.session_state.student_pattern = BASE_PATTERN.copy()
            st.session_state.selected_cell = None
            st.rerun()
    playback_component(st.session_state.student_pattern, bpm=st.session_state.bpm, label="내 장단")
    speed_controls()


def render_comparison() -> None:
    st.subheader("4단계 · 비교하고 수정하기")
    st.info("같은 빠르기와 음량 기준으로 두 장단을 들어 보고, 내 장단을 더 다듬어 보세요.")
    changed = changed_positions(st.session_state.student_pattern)
    first, second = st.columns(2)
    with first:
        pattern_grid(BASE_PATTERN, editable=False, label="기본 장단")
    with second:
        pattern_grid(st.session_state.student_pattern, editable=False, label="내가 만든 장단", changed=changed)
    playback_component(
        BASE_PATTERN,
        second_pattern=st.session_state.student_pattern,
        bpm=st.session_state.bpm,
        mode="compare",
        label="장단 비교",
    )
    speed_controls()
    st.markdown("### 들어 보고 생각해 보기")
    questions = (
        ("reflection_1", "질문 1. 기본 장단에서 어떤 부분을 바꾸었나요?"),
        ("reflection_2", "질문 2. 장단을 바꾼 후 어떤 느낌이 들었나요?"),
        ("reflection_3", "질문 3. 처음 생각한 느낌이 잘 표현되었나요?"),
        ("reflection_4", "질문 4. 다시 수정하고 싶은 부분이 있나요?"),
    )
    for key, question in questions:
        st.text_area(question, key=key, max_chars=400, height=82)
    st.text_area("장단을 바꾼 이유는 무엇인가요?", key="creation_reason", max_chars=400, height=82)
    if st.button("장단 다시 수정하기", use_container_width=True):
        st.session_state.step = 3
        st.rerun()


def feeling_value() -> str:
    if st.session_state.feeling == "나만의 느낌":
        return st.session_state.custom_feeling.strip() or "나만의 느낌 (아직 자세히 적지 않았어요)"
    return st.session_state.feeling


def render_final() -> None:
    st.subheader("5단계 · 나의 작품 완성하기")
    if not changed_positions(st.session_state.student_pattern):
        st.warning("기본 장단에서 한 곳 이상 바꾸어 보세요!")
        st.session_state.step = 3
        return
    st.text_input("작품 제목", key="title", max_chars=80, placeholder="예: 비 오는 날의 장단")
    pattern_grid(BASE_PATTERN, editable=False, label="기본 세마치장단")
    changed = changed_positions(st.session_state.student_pattern)
    pattern_grid(st.session_state.student_pattern, editable=False, label="내가 만든 최종 장단", changed=changed)
    positions = ", ".join(
        f"{index + 1}번째 칸: {BASE_PATTERN[index]} → {st.session_state.student_pattern[index]}"
        for index in changed
    )
    st.markdown(
        f"""
        <div class="hero">
        <h2>🎨 {html.escape(st.session_state.title.strip() or '나만의 장단')}</h2>
        <p><b>표현하고 싶은 느낌:</b> {html.escape(feeling_value())}</p>
        <p><b>기본 장단에서 변경된 칸:</b> {len(changed)}칸</p>
        <p><b>변경된 위치와 소리:</b> {html.escape(positions)}</p>
        <p><b>장단을 바꾼 이유:</b> {html.escape(st.session_state.creation_reason.strip() or '아직 적지 않았어요')}</p>
        <p><b>기본 장단과 비교한 느낌:</b> {html.escape(st.session_state.reflection_2.strip() or '아직 적지 않았어요')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    playback_component(st.session_state.student_pattern, bpm=st.session_state.bpm, label="최종 장단")
    st.markdown(
        "**여러분이 만든 장단을 입으로 읽고 양손으로 무릎을 치며 두 번 연속 표현해 보세요. "
        "친구들에게 어떤 느낌을 표현하고 싶었는지 소개해 보세요.**"
    )
    st.markdown("### 나의 연습 돌아보기")
    for item in SELF_CHECK:
        st.checkbox(item, key=f"check_{item}")
        st.session_state.self_check[item] = st.session_state[f"check_{item}"]
    st.caption("자기 평가는 점수나 순위가 아니에요. 내가 해 본 일을 스스로 돌아보는 체크리스트예요.")
    st.caption("위 플레이어에서 ‘최종 장단 듣기’ 또는 ‘반복 듣기 (3번)’를 눌러 작품을 다시 들어 보세요.")


def render_navigation() -> None:
    step = st.session_state.step
    if step == 0:
        return
    st.divider()
    left, right = st.columns(2)
    with left:
        if st.button("← 이전 단계", use_container_width=True, disabled=step == 1):
            st.session_state.step -= 1
            st.rerun()
    with right:
        if step < 5 and st.button("다음 단계 →", type="primary", use_container_width=True):
            if step == 3 and not changed_positions(st.session_state.student_pattern):
                st.warning("기본 장단에서 한 곳 이상 바꾸어 보세요!")
            elif step == 4:
                empty = [
                    number for number in range(1, 5)
                    if not st.session_state[f"reflection_{number}"].strip()
                ]
                if empty or not st.session_state.creation_reason.strip():
                    st.warning("두 장단을 들어 보고 달라진 느낌과 장단을 바꾼 이유를 적어 보세요!")
                else:
                    st.session_state.step = 5
                    st.rerun()
            else:
                st.session_state.step += 1
                st.rerun()


def main() -> None:
    st.set_page_config(page_title=TITLE, page_icon="🥁", layout="wide")
    initialize_state()
    render_header()
    show_progress()
    step = st.session_state.step
    if step == 0:
        render_intro()
    elif step == 1:
        render_basics()
    elif step == 2:
        render_sound_exploration()
    elif step == 3:
        render_editor()
    elif step == 4:
        render_comparison()
    elif step == 5:
        render_final()
    render_navigation()
    st.markdown(
        "<div class='footer-note'>장단 자료: 세마치장단 학습용 기본 장단꼴을 바탕으로 구성했습니다. "
        "소리: NumPy로 만든 자체 연습용 합성 타악음이며 실제 장구 녹음이 아닙니다. "
        "창작 결과는 현재 접속 세션에서만 사용하며 저장·전송하지 않습니다.</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
