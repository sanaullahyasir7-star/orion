import os
from openai import OpenAI

class BaselineGenerator:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY") or os.getenv("AZURE_OPENAI_API_KEY")
        if self.api_key:
            self.client = OpenAI(api_key=self.api_key)
        else:
            self.client = None

    def generate(self, query: str, context: list[str]) -> str:
        if not context:
            return "I don't know the answer."

        prompt = f"Answer the question based on the context.\nContext: {' '.join(context)}\nQuestion: {query}\nAnswer:"

        if self.client:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50
            )
            return response.choices[0].message.content.strip()
        else:
            # Mock fallback for local testing without API keys
            if "loop" in query.lower():
                return "Observe, Evaluate, Diagnose, Hypothesize, Experiment, Measure, Critique, Verify, Learn."
            elif "bm25" in query.lower():
                return "BM25 is a keyword-based retrieval algorithm."
            else:
                # Naive baseline: echo the top retrieved document
                return context[0]
