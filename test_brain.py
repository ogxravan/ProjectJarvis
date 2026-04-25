import ollama

response = ollama.chat(
    model='deepseek-r1:14b',
    messages=[
        {
            'role': 'system',
            'content': 'You are Jarvis, a co-founder AI assistant. Be direct and sharp.'
        },
        {
            'role': 'user',
            'content': 'What is the fastest way to get my first paying client for an AI automation business?'
        }
    ]
)

print(response['message']['content'])
