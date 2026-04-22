import os
import hashlib
import base64
import time
from flask import Flask, request, jsonify, send_from_directory
from database import init_db, log_history, get_history, get_challenges, verify_challenge, add_user_score, get_leaderboard, DB_FILE

try:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad, unpad
    from Crypto.PublicKey import RSA
    from Crypto.Cipher import PKCS1_v1_5
except ImportError:
    pass

app = Flask(__name__, static_folder='frontend')

# Initialize DB on startup
if not os.path.exists(DB_FILE):
    init_db()

# ---- CRYPTO UTILS ----
def caesar_cipher(text, shift, action):
    shift = shift % 26
    if action == 'decrypt':
        shift = (26 - shift) % 26
    result = []
    for char in text:
        if char.isalpha():
            base = ord('A') if char.isupper() else ord('a')
            result.append(chr(((ord(char) - base + shift) % 26) + base))
        else:
            result.append(char)
    return ''.join(result)

def vigenere_cipher(text, key, action):
    result = []
    key = ''.join([c for c in key if c.isalpha()]).upper()
    if not key:
        return text
    j = 0
    for char in text:
        if char.isalpha():
            is_upper = char.isupper()
            shift = ord(key[j % len(key)]) - 65
            base = 65 if is_upper else 97
            char_code = ord(char) - base
            if action == 'encrypt':
                char_code = (char_code + shift) % 26
            else:
                char_code = (char_code - shift + 26) % 26
            result.append(chr(char_code + base))
            j += 1
        else:
            result.append(char)
    return ''.join(result)

def process_single(text, algorithm, action, key_input, shift_input):
    if algorithm == 'MD5':
        return hashlib.md5(text.encode('utf-8')).hexdigest()
    elif algorithm == 'SHA-1':
        return hashlib.sha1(text.encode('utf-8')).hexdigest()
    elif algorithm == 'SHA-256':
        return hashlib.sha256(text.encode('utf-8')).hexdigest()
    elif algorithm == 'SHA-512':
        return hashlib.sha512(text.encode('utf-8')).hexdigest()
    elif algorithm == 'Base64':
        if action == 'encrypt':
            return base64.b64encode(text.encode('utf-8')).decode('utf-8')
        else:
            try:
                return base64.b64decode(text.encode('utf-8')).decode('utf-8')
            except:
                raise Exception("Invalid Base64 string")
    elif algorithm == 'AES':
        if not key_input:
            raise Exception("Key is required for AES")
        aes_key = hashlib.sha256(key_input.encode('utf-8')).digest()
        iv = b'\x00' * 16
        if action == 'encrypt':
            cipher = AES.new(aes_key, AES.MODE_CBC, iv)
            ct = cipher.encrypt(pad(text.encode('utf-8'), AES.block_size))
            return ct.hex()
        else:
            ct_bytes = bytes.fromhex(text)
            cipher = AES.new(aes_key, AES.MODE_CBC, iv)
            pt = unpad(cipher.decrypt(ct_bytes), AES.block_size)
            return pt.decode('utf-8')
    elif algorithm == 'RSA':
        if action == 'encrypt':
            key = RSA.generate(2048)
            pub = key.publickey()
            priv = key.export_key().decode('utf-8')
            cipher_rsa = PKCS1_v1_5.new(pub)
            enc_data = cipher_rsa.encrypt(text.encode('utf-8'))
            enc_b64 = base64.b64encode(enc_data).decode('utf-8')
            return f"---ENCRYPTED---\n{enc_b64}\n\n---PRIVATE_KEY---\n{priv}"
        else:
            if not key_input:
                raise Exception("Private Key required for RSA decrypt")
            dec_key = RSA.import_key(key_input)
            cipher_rsa = PKCS1_v1_5.new(dec_key)
            sentinel = b"ERROR"
            dec_data = cipher_rsa.decrypt(base64.b64decode(text), sentinel)
            if dec_data == sentinel:
                raise Exception("RSA Decrypt Failed")
            return dec_data.decode('utf-8')
    elif algorithm == 'Caesar':
        return caesar_cipher(text, shift_input, action)
    elif algorithm == 'Vigenère':
        if not key_input:
            raise Exception("Key required for Vigenère")
        return vigenere_cipher(text, key_input, action)
    else:
        raise Exception("Unsupported Algorithm")

# ---- ROUTES ----

@app.route('/')
def serve_index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory(app.static_folder, path)

@app.route('/api/crypto', methods=['POST'])
def crypto_api():
    try:
        data = request.json
        text = data.get('text', '')
        # Support either a single algorithm or an array for chaining
        algos = data.get('algorithms', [])
        action = data.get('action', 'encrypt')
        key = data.get('key', '')
        shift = int(data.get('shift', 3))

        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        # If single algorithm was passed instead of array, convert it
        if 'algorithm' in data:
            algos = [data['algorithm']]
            
        if not algos:
            return jsonify({'error': 'Algorithm(s) required'}), 400

        current_text = text
        start_time = time.time()
        
        # Chain through all algorithms
        chain_results = []
        for algo in algos:
            # Hash functions only support 'encrypt' (hashing)
            current_action = action
            if algo in ['MD5', 'SHA-1', 'SHA-256', 'SHA-512']:
                current_action = 'encrypt'
                
            out = process_single(current_text, algo, current_action, key, shift)
            current_text = out
            chain_results.append({'algorithm': algo, 'output': out})
            
        exec_time = round((time.time() - start_time) * 1000, 2)
        final_output = current_text
        
        # Log to history
        algo_name = " -> ".join(algos)
        log_history(text, f"{action.upper()}: {algo_name}", final_output)
        
        return jsonify({
            'result': final_output,
            'chain': chain_results,
            'time_ms': exec_time
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/history', methods=['GET'])
def get_history_api():
    return jsonify(get_history(20))

@app.route('/api/history/clear', methods=['DELETE'])
def api_clear_history():
    from database import clear_history
    clear_history()
    return jsonify({"success": True})

@app.route('/api/challenges', methods=['GET'])
def challenges_api():
    return jsonify(get_challenges())

@app.route('/api/challenge/verify', methods=['POST'])
def challenge_verify():
    data = request.json
    cid = data.get('challenge_id')
    guess = data.get('guess')
    username = data.get('username', 'Guest')
    
    if verify_challenge(cid, guess):
        # Find points for this challenge
        challs = get_challenges()
        points = next((c['points'] for c in challs if c['id'] == cid), 10)
        # Add score
        add_user_score(username, points)
        return jsonify({'success': True, 'message': f'Correct! You earned {points} points.'})
    else:
        return jsonify({'success': False, 'message': 'Incorrect guess.'})
        
@app.route('/api/leaderboard', methods=['GET'])
def leaderboard_api():
    return jsonify(get_leaderboard())

if __name__ == '__main__':
    import threading
    import webbrowser
    
    def open_browser():
        time.sleep(1) # wait for server to start
        webbrowser.open('http://127.0.0.1:3000/')
        
    threading.Thread(target=open_browser, daemon=True).start()
    app.run(port=3000, debug=False)
