import asyncio
import os
from playwright.async_api import async_playwright

def parse_netscape_cookies(file_path):
    cookies = []
    if not os.path.exists(file_path):
        print(f"Warning: Cookie file {file_path} not found. Running without cookies.")
        return cookies
        
    with open(file_path, 'r') as f:
        for line in f:
            if not line.startswith('#') and line.strip():
                parts = line.strip().split('\t')
                if len(parts) >= 7:
                    cookie = {
                        'name': parts[5],
                        'value': parts[6],
                        'domain': parts[0],
                        'path': parts[2],
                        'expires': int(parts[4]),
                        'httpOnly': False,
                        # Some cookies set TRUE/FALSE, ensuring it reads boolean properly
                        'secure': parts[3].upper() == 'TRUE'
                    }
                    cookies.append(cookie)
    return cookies

async def scrape_epidemic():
    url = "https://www.epidemicsound.com/sound-effects/search/?term=rain"
    cookie_file = "env/www.epidemicsound.com_cookies.txt"
    
    print(f"Opening browser to scrape {url} ...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        # 1. Create a browser context
        context = await browser.new_context()
        
        # 2. Add cookies to the context
        cookies = parse_netscape_cookies(cookie_file)
        if cookies:
            print(f"Loading {len(cookies)} cookies from {cookie_file}...")
            await context.add_cookies(cookies)
        
        page = await context.new_page()
        
        # Navigate to the page and wait for the network to be mostly idle
        await page.goto(url, wait_until="networkidle")
        
        # Give it a couple of seconds to render React components
        await page.wait_for_timeout(3000)
        
        unique_links = set()
        last_count = 0
        retries = 0
        max_retries = 3
        
        print("Scrolling dan mengekstrak tautan lagu...")
        # Loop to scroll and extract because the list is virtualized (items disappear from DOM)
        for i in range(30):  # Maximum 30 scrolls
            # Extract links currently visible in the DOM
            current_links = await page.evaluate('''() => {
                const elements = document.querySelectorAll('a[href^="/sound-effects/tracks/"]');
                return Array.from(elements).map(a => "https://www.epidemicsound.com" + a.getAttribute('href'));
            }''')
            
            for link in current_links:
                unique_links.add(link)
                
            # Check if we found new links
            if len(unique_links) == last_count:
                retries += 1
                if retries >= max_retries:
                    print("Reached the end of the list or no new items loading.")
                    break
            else:
                retries = 0
                last_count = len(unique_links)
                print(f"Scroll {i+1}: Ditemukan {last_count} tautan unik sejauh ini...")
                
            # Scroll down to load the next chunk
            await page.evaluate("window.scrollBy(0, 1000)")
            await page.wait_for_timeout(1500)
        
        await browser.close()
        
        unique_links = list(unique_links)
        
        if unique_links:
            print(f"\nSelesai! Total ada {len(unique_links)} tautan unik track:")
            # Save them to the links file
            with open("brainwave-rain/links-rain.txt", "w") as f:
                for link in unique_links:
                    f.write(link + "\n")
            print("Tautan disimpan ke brainwave-rain/links-rain.txt")
        else:
            print("No links found. Epidemic Sound might be blocking the headless browser or the page structure has changed.")

if __name__ == "__main__":
    asyncio.run(scrape_epidemic())