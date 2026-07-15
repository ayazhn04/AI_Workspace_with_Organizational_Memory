import { execFile } from "child_process";
import path from "path";
import { config } from "../config/index.js";
import {
  updateMeetingStatus,
  updateMeetingTranscript,
  updateMeetingAiOutput,
} from "../db/meetings.js";

export async function processMeeting(meetingId: string, filePath: string): Promise<void> {
  try {
    await updateMeetingStatus(meetingId, "transcribing");

    const transcript = await transcribeWithLocalWhisper(filePath);
    await updateMeetingTranscript(meetingId, transcript);

    await updateMeetingStatus(meetingId, "summarizing");

    const aiOutputJsonString = await generateSummaryWithOllama(transcript);
    await updateMeetingAiOutput(meetingId, aiOutputJsonString);

    await updateMeetingStatus(meetingId, "done");
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    await updateMeetingStatus(meetingId, "failed", message);
  }
}

/** Local whisper via Python (faster-whisper). Returns transcript text. */
async function transcribeWithLocalWhisper(filePath: string): Promise<string> {
  const projectRoot = process.cwd();

  // Use the venv python so it always finds faster-whisper
  const pythonExe =
    process.platform === "win32"
      ? path.join(projectRoot, ".venv", "Scripts", "python.exe")
      : "python3";

  const scriptPath = path.join(projectRoot, "scripts", "transcribe.py");
  const modelSize = process.env.WHISPER_MODEL || "small";

  const stdout = await execFilePromise(pythonExe, [scriptPath, filePath, modelSize], {
    maxBuffer: 20 * 1024 * 1024,
  });

  let parsed: any;
  try {
    parsed = JSON.parse(stdout.trim());
  } catch {
    throw new Error("Local whisper returned non-JSON output:\n" + stdout);
  }

  const text = parsed?.text?.trim();
  if (!text) throw new Error("Empty transcript from local whisper");
  return text;
}

/** Ollama summary: returns STRING that is valid JSON (so you can store in DB as text) */
async function generateSummaryWithOllama(transcript: string): Promise<string> {
  const model = process.env.OLLAMA_MODEL || "llama3.1:8b";

  const system = `You are a meeting summarizer. Given a transcript, produce a structured JSON summary.
Include: title, keyPoints (array of strings), actionItems (array of {task, assignee?, dueDate?}), 
decisions (array of strings), nextSteps (array of strings).
Return ONLY valid JSON, no markdown or extra text.`;

  const resp = await fetch("http://localhost:11434/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model,
      stream: false,
      messages: [
        { role: "system", content: system },
        { role: "user", content: transcript },
      ],
    }),
  });

  if (!resp.ok) {
    const errText = await resp.text();
    throw new Error(`Ollama error ${resp.status}: ${errText}`);
  }

  const data: any = await resp.json();
  const text = data?.message?.content?.trim();
  if (!text) throw new Error("Empty response from Ollama");

  // ensure we store valid JSON string
  const jsonString = ensureJsonString(text);
  return jsonString;
}

/** Promisified execFile that returns stdout */
function execFilePromise(
  file: string,
  args: string[],
  opts?: { maxBuffer?: number }
): Promise<string> {
  return new Promise((resolve, reject) => {
    execFile(file, args, { maxBuffer: opts?.maxBuffer }, (err, stdout, stderr) => {
      if (err) return reject(new Error((stderr || "") + err.message));
      resolve(stdout);
    });
  });
}

/** Some models sometimes add text before/after JSON. This extracts the first {...} block. */
function ensureJsonString(text: string): string {
  // First try strict parse
  try {
    JSON.parse(text);
    return text;
  } catch {
    // Try to extract JSON object substring
    const start = text.indexOf("{");
    const end = text.lastIndexOf("}");
    if (start !== -1 && end !== -1 && end > start) {
      const sliced = text.slice(start, end + 1);
      JSON.parse(sliced); // will throw if invalid
      return sliced;
    }
    throw new Error("Ollama did not return valid JSON");
  }
}