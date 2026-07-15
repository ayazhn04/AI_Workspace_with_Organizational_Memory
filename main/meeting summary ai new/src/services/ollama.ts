export async function summarizeWithOllama(transcript: string) {
    const schemaHint = `
  Return ONLY valid JSON. No markdown.
  Schema:
  {
    "meeting_title": string,
    "summary": { "short": string, "bullets": string[] },
    "full_notes": { "topic": string, "points": string[] }[],
    "decisions": { "decision": string, "rationale": string, "owner": string|null }[],
    "action_items": { "task": string, "details": string, "suggested_owner": string|null, "due_date": string|null, "confidence": number }[]
  }
  `;
  
    const resp = await fetch("http://localhost:11434/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: process.env.OLLAMA_MODEL || "llama3.1:8b",
        stream: false,
        messages: [
          { role: "system", content: schemaHint },
          { role: "user", content: `Transcript:\n${transcript}` }
        ]
      })
    });
  
    const data: any = await resp.json();
    const text = data?.message?.content?.trim() ?? "";
  
    // try strict JSON parse; fallback: extract first {...}
    try {
      return JSON.parse(text);
    } catch {
      const start = text.indexOf("{");
      const end = text.lastIndexOf("}");
      if (start !== -1 && end !== -1 && end > start) {
        return JSON.parse(text.slice(start, end + 1));
      }
      throw new Error("Ollama did not return valid JSON");
    }
  }