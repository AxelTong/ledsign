import network
import socket
import time
from machine import Pin
from neopixel import Neopixel

# ----- Configuration -----
NUM_PIXELS   = 144       # Number of NeoPixels in your strip/ring
NEOPIXEL_PIN = 0       # GPIO pin for NeoPixel data line
INDICATOR_PIN = 1      # GPIO pin for the indicator LED

AP_SSID     = "####"
AP_PASSWORD = "####"  # At least 8 characters for WPA2

current_r = 0
current_g = 0
current_b = 0

# Initialize indicator LED
indicator_led = Pin(INDICATOR_PIN, Pin.OUT)
indicator_led.value(1)  # Turn indicator LED ON at power-up

# Setup NeoPixel strip
# Using State Machine 0, color order "GRB" (commonly used by WS2812 / NeoPixels)
strip = Neopixel(NUM_PIXELS, 0, NEOPIXEL_PIN, "GRB")
strip.brightness(50)  # Set brightness between 1-255

# Turn all pixels off initially
for i in range(NUM_PIXELS):
    strip.set_pixel(i, (0, 0, 0))
strip.show()

# ----- Setup Access Point -----
ap = network.WLAN(network.AP_IF)
ap.config(essid=AP_SSID, password=AP_PASSWORD)  # authmode not supported!
ap.active(True)

# Wait for AP to be active
while not ap.active:
    time.sleep(1)

print("Access Point active")
print("AP network config:", ap.ifconfig())

# Once the AP is active and everything is set, turn off the indicator LED
indicator_led.value(0)

# ----- Simple HTTP Server -----
# We will listen on port 80 and handle GET and POST requests

def parse_post_data(request):
    """
    Parses a POST request body of the form:
      r=255&g=128&b=64
    Returns a dictionary, e.g.: {"r":"255", "g":"128", "b":"64"}
    """
    body = request.split('\r\n\r\n', 1)
    if len(body) < 2:
        return {}
    post_data = body[1]
    params = {}
    for pair in post_data.split('&'):
        if '=' in pair:
            key, value = pair.split('=', 1)
            params[key] = value
    return params

def handle_client(conn):
    """
    Handles an incoming client connection. We will look for POST data
    with 'r', 'g', 'b' parameters to set the color of the strip.
    """
    
    #global variables bugfix
    global current_r, current_g, current_b
    
    request = conn.recv(1024).decode()
    print("DEBUG request:\n", request)
    
    if "POST" in request:
        # Parse POST data
        params = parse_post_data(request)
        r = int(params.get('r', 0))
        g = int(params.get('g', 0))
        b = int(params.get('b', 0))
        
        # Update the NeoPixel strip
        for i in range(NUM_PIXELS):
            strip.set_pixel(i, (r, g, b))
        strip.show()
        
        # Store the new color in our global variables
        current_r = r
        current_g = g
        current_b = b
        
        # Send a simple response
        response = """\
HTTP/1.1 303 See Other
Location: /

""".format(r, g, b)
        conn.send(response)
        conn.close()
        return

    else:
        # If it's not a POST, we can serve a simple HTML form for convenience
        html = """\
HTTP/1.1 200 OK
Content-Type: text/html

<!DOCTYPE html>
<html>
<head>
  <title>Pico W NeoPixel</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>
    body {{
      margin: 0; 
      padding: 0;
      font-family: sans-serif;
      background: #f9f9f9; 
    }}
    .container {{
      max-width: 400px;
      margin: 0 auto;
      padding: 1em;
      text-align: center;
      background: #fff;
      margin-top: 5vh;
      box-shadow: 0 0 10px rgba(0,0,0,0.1);
      border-radius: 8px;
    }}
    h1 {{ margin-bottom: 1em; }}
    .slider-row {{ margin-bottom: 1.5em; }}
    label {{
      display: block;
      margin-bottom: 0.5em;
      font-weight: bold;
    }}
    input[type="range"] {{
      width: 100%;
    }}
    input[type="number"] {{
      width: 6em;
      margin-left: 1em;
    }}
    input[type="submit"] {{
      margin-top: 1em;
      padding: 0.5em 2em;
      font-size: 1em;
      cursor: pointer;
    }}
  </style>
  <script>
    function syncNumberFromSlider(sliderId, numberId) {{
      const slider = document.getElementById(sliderId);
      const numberInput = document.getElementById(numberId);
      numberInput.value = slider.value;
    }}
    function syncSliderFromNumber(sliderId, numberId) {{
      const slider = document.getElementById(sliderId);
      const numberInput = document.getElementById(numberId);
      slider.value = numberInput.value;
    }}
  </script>
</head>
<body>
  <div class="container">
    <h1>Set NeoPixel Color</h1>
    <form method="POST" action="/">
      
      <div class="slider-row">
        <label for="rSlider">Red (R):</label>
        <input type="range" id="rSlider" name="r" min="0" max="255" 
               value="{r_val}" 
               oninput="syncNumberFromSlider('rSlider','rNumber')" />
        <input type="number" id="rNumber" min="0" max="255" 
               value="{r_val}" 
               oninput="syncSliderFromNumber('rSlider','rNumber')" />
      </div>
      
      <div class="slider-row">
        <label for="gSlider">Green (G):</label>
        <input type="range" id="gSlider" name="g" min="0" max="255" 
               value="{g_val}" 
               oninput="syncNumberFromSlider('gSlider','gNumber')" />
        <input type="number" id="gNumber" min="0" max="255"
               value="{g_val}"
               oninput="syncSliderFromNumber('gSlider','gNumber')" />
      </div>
      
      <div class="slider-row">
        <label for="bSlider">Blue (B):</label>
        <input type="range" id="bSlider" name="b" min="0" max="255"
               value="{b_val}"
               oninput="syncNumberFromSlider('bSlider','bNumber')" />
        <input type="number" id="bNumber" min="0" max="255"
               value="{b_val}"
               oninput="syncSliderFromNumber('bSlider','bNumber')" />
      </div>
      
      <input type="submit" value="Set Color">
    </form>
  </div>
</body>
</html>
""".format(r_val=current_r, g_val=current_g, b_val=current_b)
        conn.send(html)
        conn.close()

# Create a socket and listen for connections
addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
s = socket.socket()
s.bind(addr)
s.listen(5)
print("Listening on", addr)

try:
    while True:
        conn, client_addr = s.accept()
        #print("Client connected:", client_addr)
        handle_client(conn)

except KeyboardInterrupt:
    s.close()
    ap.active(False)
    print("Server stopped")
