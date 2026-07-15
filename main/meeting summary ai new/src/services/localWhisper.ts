import path from "path";
import { execFile } from "child_process";

export function transcribeLocalWhisper(audioPath: string) {
  return new Promise<{ text: string }>((resolve, reject) => {
    const py = process.platform === "win32"
      ? path.join(process.cwd(), ".venv", "Scripts", "python.exe")
      : "python3";

    const script = path.join(process.cwd(), "scripts", "transcribe.py");
    const model = process.env.WHISPER_MODEL || "small";

    execFile(py, [script, audioPath, model], { maxBuffer: 20 * 1024 * 1024 }, (err, stdout, stderr) => {
      if (err) return reject(new Error(stderr || err.message));
      try {
        const parsed = JSON.parse(stdout.trim());
        resolve({ text: parsed.text });
      } catch {
        reject(new Error("Failed to parse whisper output: " + stdout));
      }
    });
  });
}