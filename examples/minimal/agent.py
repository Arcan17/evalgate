def run(text):
    if "hello" in text.lower():
        return {"response": "Hi! How can I help?"}
    return {"response": "Sorry, I can only say hello."}
