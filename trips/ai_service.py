import json
import logging
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

import os

# Get API Key from environment variable instead of hardcoding
API_KEY = os.getenv("GCP_API_KEY", "")

def generate_destination_data(query: str):
    """
    Calls Google Gemini 2.5 Flash to generate a detailed day-by-day itinerary
    and destination details, returning it as a parsed Python dictionary.
    """
    try:
        client = genai.Client(api_key=API_KEY)
        
        prompt = f"""
        You are an expert travel planner. The user has searched for the following travel destination, city, or theme: "{query}".
        Your job is to generate a highly detailed and accurate travel profile and trip plan for this specific place.
        If the query is a specific city, town, or country (like "Junagadh", "Kerala", "Paris"), you MUST plan a realistic itinerary specifically for that place.
        If the query is a vague theme (e.g. "beach"), pick the best, most popular specific city that matches it.
        
        Generate a complete travel profile for this destination with a highly detailed day-by-day itinerary.
        
        Return ONLY a valid JSON object with the following exact structure, no markdown formatting or extra text:
        {{
            "name": "Name of the city or specific destination",
            "country": "Country name",
            "region": "One of: Asia, Europe, Americas, Middle East, Africa, Oceania",
            "emoji": "A single emoji representing the place",
            "tagline": "A short, catchy tagline (max 50 chars)",
            "description": "A 2-3 sentence enticing description",
            "image_url": "A realistic Unsplash image URL (e.g., https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?w=800&h=500&fit=crop)",
            "avg_daily_cost": 3000, 
            "currency": "₹",
            "best_time": "e.g., Oct - Mar",
            "highlights": ["Highlight 1", "Highlight 2", "Highlight 3", "Highlight 4"],
            "tags": ["tag1", "tag2", "tag3"],
            "itinerary": [
                {{
                    "day": 1,
                    "title": "Arrival & City Tour",
                    "description": "Detailed description of what to do on day 1",
                    "activities": ["Activity 1", "Activity 2"]
                }},
                {{
                    "day": 2,
                    "title": "Adventure & Nature",
                    "description": "Detailed description for day 2",
                    "activities": ["Activity 3", "Activity 4"]
                }},
                {{
                    "day": 3,
                    "title": "Culture & Departure",
                    "description": "Detailed description for day 3",
                    "activities": ["Activity 5", "Activity 6"]
                }}
            ]
        }}
        Make sure the JSON is perfectly formatted. Do not wrap it in ```json tags.
        """

        response = client.models.generate_content(
            model='gemini-flash-latest',
            contents=prompt,
        )
        
        raw_text = response.text.strip()
        
        # In case the model returns markdown code blocks, strip them
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:]
        elif raw_text.startswith("```"):
            raw_text = raw_text[3:]
            
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3]
            
        raw_text = raw_text.strip()
        
        data = json.loads(raw_text)
        return data
        
    except Exception as e:
        logger.error(f"Error generating destination for query '{query}': {str(e)}")
        return None
