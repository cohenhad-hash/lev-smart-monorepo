import os
from google import genai


async def generate_response(message: str) -> str:
    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is not configured")

    client = genai.Client(api_key=api_key)

    response = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"""
        You are a helpful AI learning assistant.

        Respond in the same language as the user's message.
        - If the user writes in Hebrew, respond in natural, fluent Hebrew.
        - If the user writes in English, respond in English.
        - If the user writes in another language, respond in that language.
        - Do not switch languages unless explicitly requested.

        User message:
        {message}
        """
    )

    return response.text or "No response generated."