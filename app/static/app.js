const state = {
  stream: null,
  sessionId: null,
  audioContext: null,
  scriptNode: null,
  analyserSource: null,
  audioBuffer: [],
  audioSamples: 0,
  sampleRate: 16000,
};

const el = {
  status: document.getElementById("status"),
  scenario: document.getElementById("scenario"),
  preview: document.getElementById("preview"),
  frameCanvas: document.getElementById("frameCanvas"),
  initBtn: document.getElementById("initBtn"),
  createSessionBtn: document.getElementById("createSessionBtn"),
  analyzeBtn: document.getElementById("analyzeBtn"),
  camChip: document.getElementById("camChip"),
  micChip: document.getElementById("micChip"),
  sessionId: document.getElementById("sessionId"),
  emotion: document.getElementById("emotion"),
  confidence: document.getElementById("confidence"),
  vad: document.getElementById("vad"),
  trend: document.getElementById("trend"),
  raw: document.getElementById("raw"),
};

function setStatus(text, isError = false) {
  el.status.textContent = `状态：${text}`;
  el.status.style.color = isError ? "#ef6464" : "#9eb9b6";
}

async function initMedia() {
  try {
    setStatus("请求摄像头与麦克风权限...");
    state.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 1280, height: 720, frameRate: 24 },
      audio: true,
    });

    el.preview.srcObject = state.stream;

    const audioTrack = state.stream.getAudioTracks()[0];
    if (!audioTrack) {
      throw new Error("未检测到音频轨道");
    }

    state.audioContext = new AudioContext();
    state.sampleRate = state.audioContext.sampleRate;
    state.analyserSource = state.audioContext.createMediaStreamSource(state.stream);
    state.scriptNode = state.audioContext.createScriptProcessor(4096, 1, 1);

    state.scriptNode.onaudioprocess = (event) => {
      const input = event.inputBuffer.getChannelData(0);
      const copy = new Float32Array(input.length);
      copy.set(input);
      state.audioBuffer.push(copy);
      state.audioSamples += copy.length;

      const maxSamples = Math.floor(state.sampleRate * 2.5);
      while (state.audioSamples > maxSamples && state.audioBuffer.length > 0) {
        const removed = state.audioBuffer.shift();
        state.audioSamples -= removed.length;
      }
    };

    state.analyserSource.connect(state.scriptNode);
    state.scriptNode.connect(state.audioContext.destination);

    el.camChip.textContent = "Camera: On";
    el.micChip.textContent = "Mic: On";
    setStatus("设备初始化成功");
  } catch (error) {
    setStatus(`初始化失败：${error.message}`, true);
  }
}

function captureVideoBase64() {
  const ctx = el.frameCanvas.getContext("2d");
  const { videoWidth, videoHeight } = el.preview;

  if (!videoWidth || !videoHeight) {
    throw new Error("视频流未就绪");
  }

  el.frameCanvas.width = videoWidth;
  el.frameCanvas.height = videoHeight;
  ctx.drawImage(el.preview, 0, 0, videoWidth, videoHeight);

  const dataUrl = el.frameCanvas.toDataURL("image/jpeg", 0.8);
  return dataUrl.split(",")[1];
}

function mergeAudioBuffer() {
  if (!state.audioBuffer.length || state.audioSamples < 4000) {
    throw new Error("音频数据不足，请先说话 1 秒再分析");
  }

  const merged = new Float32Array(state.audioSamples);
  let offset = 0;
  for (const chunk of state.audioBuffer) {
    merged.set(chunk, offset);
    offset += chunk.length;
  }
  return merged;
}

function floatTo16BitPCM(float32Array) {
  const buffer = new ArrayBuffer(float32Array.length * 2);
  const view = new DataView(buffer);

  for (let i = 0; i < float32Array.length; i += 1) {
    let sample = Math.max(-1, Math.min(1, float32Array[i]));
    sample = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
    view.setInt16(i * 2, sample, true);
  }

  return buffer;
}

function encodeWavBase64(float32Array, sampleRate) {
  const pcm = floatTo16BitPCM(float32Array);
  const wavBuffer = new ArrayBuffer(44 + pcm.byteLength);
  const view = new DataView(wavBuffer);

  const writeString = (offset, value) => {
    for (let i = 0; i < value.length; i += 1) {
      view.setUint8(offset + i, value.charCodeAt(i));
    }
  };

  writeString(0, "RIFF");
  view.setUint32(4, 36 + pcm.byteLength, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, pcm.byteLength, true);

  new Uint8Array(wavBuffer, 44).set(new Uint8Array(pcm));

  let binary = "";
  const bytes = new Uint8Array(wavBuffer);
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const sub = bytes.subarray(i, i + chunkSize);
    binary += String.fromCharCode(...sub);
  }
  return btoa(binary);
}

async function createSession() {
  try {
    setStatus("创建会话中...");
    const payload = {
      user_id: `web-${Date.now()}`,
      scenario: el.scenario.value,
      consent: {
        granted: true,
        scope: ["audio", "video", "behavior", "report"],
        timestamp: new Date().toISOString(),
      },
    };

    const resp = await fetch("/v1/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(`创建会话失败：${resp.status} ${text}`);
    }

    const data = await resp.json();
    state.sessionId = data.session_id;
    el.sessionId.textContent = state.sessionId;
    setStatus("会话创建成功");
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function analyzeNow() {
  if (!state.sessionId) {
    setStatus("请先创建会话", true);
    return;
  }

  if (!state.stream) {
    setStatus("请先初始化设备", true);
    return;
  }

  try {
    setStatus("分析中...");

    const frameBase64 = captureVideoBase64();
    const mergedAudio = mergeAudioBuffer();
    const audioBase64 = encodeWavBase64(mergedAudio, state.sampleRate);

    const now = new Date().toISOString();
    const payload = {
      session_id: state.sessionId,
      window: {
        window_id: `w-${Date.now()}`,
        start_ts: now,
        end_ts: now,
        sync_error_ms: 0,
      },
      video: {
        video_frame_base64: frameBase64,
      },
      audio: {
        audio_data_base64: audioBase64,
        sample_rate_hz: state.sampleRate,
      },
      behavior: {
        event_count: 0,
        active_time_ms: 1000,
        error_count: 0,
      },
    };

    const resp = await fetch("/v1/realtime/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(`分析失败：${resp.status} ${text}`);
    }

    const data = await resp.json();
    el.emotion.textContent = data.emotion_label;
    el.confidence.textContent = Number(data.confidence).toFixed(3);
    el.vad.textContent = `V=${data.vad_score.valence}, A=${data.vad_score.arousal}, D=${data.vad_score.dominance}`;
    el.trend.textContent = data.trend_30s;
    el.raw.textContent = JSON.stringify(data, null, 2);

    setStatus("分析完成");
  } catch (error) {
    setStatus(error.message, true);
  }
}

el.initBtn.addEventListener("click", initMedia);
el.createSessionBtn.addEventListener("click", createSession);
el.analyzeBtn.addEventListener("click", analyzeNow);
