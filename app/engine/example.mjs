export default function (pi) {
  pi.registerTool({
    name: "count_words",
    description: "Считает слова в тексте",
    parameters: {
      type: "object",
      properties: { text: { type: "string" } },
      required: ["text"],
    },
    async execute(toolCallId, { text }, signal) {
      signal.throwIfAborted();
      return {
        content: [
          {
            type: "text",
            text: String(text.trim().split(/\s+/).filter(Boolean).length),
          },
        ],
      };
    },
  });
}
