import os
import json
import time
from datetime import datetime
import requests
from atproto import Client

class BlueskyAutomation:
    def __init__(self):
        # Initialize Bluesky client
        self.client = Client()
        self.bluesky_handle = os.environ.get('BLUESKY_HANDLE')
        self.bluesky_password = os.environ.get('BLUESKY_PASSWORD')
        self.openrouter_api_key = os.environ.get('OPENROUTER_API_KEY')
        
        # Trend source profile
        self.trend_profile = "nowbreezing.ntw.app"
        
        # Login to Bluesky
        self.login()
    
    def login(self):
        """Login to Bluesky"""
        try:
            self.client.login(self.bluesky_handle, self.bluesky_password)
            print(f"✅ Logged in as {self.bluesky_handle}")
        except Exception as e:
            print(f"❌ Login failed: {e}")
            raise
    
    def get_profile_did(self, handle):
        """Get DID (Decentralized Identifier) from handle"""
        try:
            profile = self.client.app.bsky.actor.get_profile({'actor': handle})
            return profile.did
        except Exception as e:
            print(f"❌ Error getting profile DID: {e}")
            return None
    
    def fetch_latest_trends(self):
        """Fetch the latest post from the trend profile and extract top 5 trends"""
        try:
            did = self.get_profile_did(self.trend_profile)
            if not did:
                return []
            
            # Get latest posts from the profile
            feed = self.client.app.bsky.feed.get_author_feed({
                'actor': did,
                'limit': 1
            })
            
            if not feed.feed:
                print("❌ No posts found from trend profile")
                return []
            
            latest_post = feed.feed[0].post.record.text
            print(f"📊 Latest trend post: {latest_post[:100]}...")
            
            # Extract trends (assuming format with numbered list or hashtags)
            trends = self.parse_trends(latest_post)
            return trends[:5]  # Top 5 trends
            
        except Exception as e:
            print(f"❌ Error fetching trends: {e}")
            return []
    
    def parse_trends(self, text):
        """Parse trends from text - handles various formats"""
        trends = []
        lines = text.split('\n')
        
        for line in lines:
            line = line.strip()
            # Skip empty lines
            if not line:
                continue
            
            # Remove numbering (1., 2., etc.)
            if line and line[0].isdigit():
                line = line.split('.', 1)[-1].strip()
            
            # Remove bullet points
            if line.startswith('•') or line.startswith('-'):
                line = line[1:].strip()
            
            # Extract hashtags
            if '#' in line:
                # Get the hashtag
                hashtag = line.split('#')[1].split()[0]
                trends.append(f"#{hashtag}")
            elif line:
                # Take the line as is
                trends.append(line)
        
        return [t for t in trends if t][:5]
    
    def generate_post_with_grok(self, trend):
        """Generate a post about the trend using Grok via OpenRouter"""
        try:
            url = "https://openrouter.ai/api/v1/chat/completions"
            
            headers = {
                "Authorization": f"Bearer {self.openrouter_api_key}",
                "Content-Type": "application/json"
            }
            
            prompt = f"""Create an engaging, informative Bluesky post about this trending topic: {trend}

Requirements:
- Keep it under 280 characters
- Be informative and engaging
- Include relevant context
- Natural conversational tone
- NO hashtags unless the trend itself is a hashtag
- Make it interesting and worth reading

Just write the post text, nothing else."""
            
            data = {
                "model": "x-ai/grok-beta",
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            }
            
            response = requests.post(url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            generated_post = result['choices'][0]['message']['content'].strip()
            
            # Clean up the post
            generated_post = generated_post.replace('"', '').strip()
            
            # Ensure it's not too long
            if len(generated_post) > 300:
                generated_post = generated_post[:297] + "..."
            
            print(f"✨ Generated post: {generated_post}")
            return generated_post
            
        except Exception as e:
            print(f"❌ Error generating post with Grok: {e}")
            # Fallback post
            return f"Interesting developments around {trend}. What are your thoughts?"
    
    def post_to_bluesky(self, text):
        """Post to Bluesky"""
        try:
            self.client.send_post(text=text)
            print(f"✅ Posted successfully: {text[:50]}...")
            return True
        except Exception as e:
            print(f"❌ Error posting to Bluesky: {e}")
            return False
    
    def run_posting_cycle(self):
        """Run one cycle of fetching trends and posting"""
        print(f"\n🚀 Starting posting cycle at {datetime.now()}")
        
        # Fetch latest trends
        trends = self.fetch_latest_trends()
        
        if not trends:
            print("⚠️ No trends found, skipping this cycle")
            return
        
        print(f"📈 Found {len(trends)} trends: {trends}")
        
        # Generate and post for each trend
        successful_posts = 0
        for i, trend in enumerate(trends, 1):
            print(f"\n--- Processing trend {i}/{len(trends)}: {trend} ---")
            
            # Generate post
            post_text = self.generate_post_with_grok(trend)
            
            # Post to Bluesky
            if self.post_to_bluesky(post_text):
                successful_posts += 1
            
            # Wait between posts to avoid rate limiting (except for last post)
            if i < len(trends):
                wait_time = 10
                print(f"⏳ Waiting {wait_time} seconds before next post...")
                time.sleep(wait_time)
        
        print(f"\n✅ Posting cycle complete: {successful_posts}/{len(trends)} posts successful")

def main():
    """Main function to run the automation"""
    print("🤖 Bluesky Automated Posting System")
    print("=" * 50)
    
    # Verify environment variables
    required_vars = ['BLUESKY_HANDLE', 'BLUESKY_PASSWORD', 'OPENROUTER_API_KEY']
    missing_vars = [var for var in required_vars if not os.environ.get(var)]
    
    if missing_vars:
        print(f"❌ Missing environment variables: {', '.join(missing_vars)}")
        return
    
    # Initialize automation
    automation = BlueskyAutomation()
    
    # Run the posting cycle
    automation.run_posting_cycle()
    
    print("\n🎉 Automation completed successfully!")

if __name__ == "__main__":
    main()
