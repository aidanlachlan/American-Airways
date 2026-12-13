from rag import answer

if __name__ == "__main__":
    while True:
        question = input("Ask American Airways a question: ").strip()

        if question.lower() in ("quit", "exit"):
            break
        if not question:
            continue

        print(f"Response from American Airways: {answer(question)['answer']}")
