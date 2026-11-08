from openai import OpenAI
import numpy as np
import chromadb

from faq import FAQ_ENTRIES

print("python")

client = OpenAI()
chroma = chromadb.PersistentClient(path="./db")

collection = chroma.get_or_create_collection("american_airways_faq")

def embed(text):
   response = client.embeddings.create(
    input=text, model="text-embedding-3-small"
    )
   
   return response.data[0].embedding

if collection.count() == 0:
    faq_index = []
    for i, entry in enumerate(FAQ_ENTRIES):
        collection.add(
            ids=[str(i)],
            embeddings=[embed(entry)],
            documents=[entry],
        )
    print(f"stored {collection.count()}. FAQ entries")


# def similarity(embedding_a, embedding_b):
#     return np.dot(embedding_a, embedding_b)



def search(question, top_k = 3):
    results = collection.query(
        query_embeddings= [embed(question)],
        n_results=top_k,
    )
    return results["documents"][0]


# results = search(question)
# for result in results:
#     print(result)


def answer(question):
    #RETRIEVE
    retrieved = search(question)
    
    #AUGMENT
    context = "\n\n-----\n\n".join(retrieved)
    print(context)
    
    #GENERATE
    response = client.responses.create(
        model="gpt-4o-mini",
        instructions=("You are a customer support assistant for American Airways. Answer the customer's question using the FAQ entries belwow. FAQ entries:\n" + context),
        input=question,
    )
    return response.output_text

while True:
    question = input("Ask American Airways a question: ").strip()

    if question.lower() in ("quit", "exit"):
        break
    if not question:
        continue

    print(f"Response from American Airways: {answer(question)}")