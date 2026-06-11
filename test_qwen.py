import ollama

response = ollama.chat(
    model="qwen2.5:3b",
    messages=[
        {
            "role": "user",
            "content": "Act like a difficult enterprise customer."
        }
    ]
)

print(response["message"]["content"])