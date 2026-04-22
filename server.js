const express = require('express');
const crypto = require('crypto');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

// Basic Caesar Cipher implementation
function caesarCipher(text, shift, action) {
    if (action === 'decrypt') shift = (26 - (shift % 26)) % 26;
    else shift = shift % 26;
    
    return text.replace(/[a-zA-Z]/g, (char) => {
        const base = char <= 'Z' ? 65 : 97;
        return String.fromCharCode(((char.charCodeAt(0) - base + shift) % 26) + base);
    });
}

// Basic Vigenère Cipher implementation
function vigenereCipher(text, key, action) {
    let result = '';
    let j = 0;
    key = key.toUpperCase();
    
    for (let i = 0; i < text.length; i++) {
        const char = text[i];
        if (/[a-zA-Z]/.test(char)) {
            const isUpper = char === char.toUpperCase();
            const shift = key[j % key.length].charCodeAt(0) - 65;
            const base = isUpper ? 65 : 97;
            
            let charCode = char.charCodeAt(0) - base;
            if (action === 'encrypt') {
                charCode = (charCode + shift) % 26;
            } else {
                charCode = (charCode - shift + 26) % 26;
            }
            
            result += String.fromCharCode(charCode + base);
            j++;
        } else {
            result += char;
        }
    }
    return result;
}

app.post('/api/crypto', (req, res) => {
    try {
        const { text, algorithm, action, key, shift } = req.body;

        if (!text) {
            return res.status(400).json({ error: 'Text input is required' });
        }

        let result = '';

        switch (algorithm) {
            case 'MD5':
                result = crypto.createHash('md5').update(text).digest('hex');
                break;
            case 'SHA-1':
                result = crypto.createHash('sha1').update(text).digest('hex');
                break;
            case 'SHA-256':
                result = crypto.createHash('sha256').update(text).digest('hex');
                break;
            case 'SHA-512':
                result = crypto.createHash('sha512').update(text).digest('hex');
                break;
            case 'Base64':
                if (action === 'encrypt') {
                    result = Buffer.from(text).toString('base64');
                } else {
                    result = Buffer.from(text, 'base64').toString('utf8');
                }
                break;
            case 'AES':
                if (!key) return res.status(400).json({ error: 'Key is required for AES' });
                // Ensure key is 32 bytes for aes-256-cbc
                const aesKey = crypto.createHash('sha256').update(key).digest();
                const iv = Buffer.alloc(16, 0); // Static IV for simplicity in this demo
                
                if (action === 'encrypt') {
                    const cipher = crypto.createCipheriv('aes-256-cbc', aesKey, iv);
                    result = cipher.update(text, 'utf8', 'hex');
                    result += cipher.final('hex');
                } else {
                    const decipher = crypto.createDecipheriv('aes-256-cbc', aesKey, iv);
                    result = decipher.update(text, 'hex', 'utf8');
                    result += decipher.final('utf8');
                }
                break;
            case 'RSA':
                if (action === 'encrypt') {
                    const { publicKey, privateKey } = crypto.generateKeyPairSync('rsa', {
                        modulusLength: 2048,
                        publicKeyEncoding: { type: 'spki', format: 'pem' },
                        privateKeyEncoding: { type: 'pkcs8', format: 'pem' }
                    });
                    const buffer = Buffer.from(text);
                    const encrypted = crypto.publicEncrypt(publicKey, buffer);
                    result = `-----BEGIN ENCRYPTED MESSAGE-----\n${encrypted.toString('base64')}\n\n-----PRIVATE KEY TO DECRYPT-----\n${privateKey}`;
                } else {
                    if (!key) return res.status(400).json({ error: 'Private Key is required to decrypt RSA' });
                    try {
                        const buffer = Buffer.from(text, 'base64');
                        const decrypted = crypto.privateDecrypt(key, buffer);
                        result = decrypted.toString('utf8');
                    } catch (e) {
                         return res.status(400).json({ error: 'RSA Decryption failed. Ensure the input is the base64 string and the key is a valid PEM private key.' });
                    }
                }
                break;
            case 'Caesar':
                const shiftAmt = parseInt(shift) || 3;
                result = caesarCipher(text, shiftAmt, action);
                break;
            case 'Vigenère':
                if (!key) return res.status(400).json({ error: 'Key is required for Vigenère cipher' });
                result = vigenereCipher(text, key, action);
                break;
            default:
                return res.status(400).json({ error: 'Unsupported algorithm' });
        }

        res.json({ result });
    } catch (error) {
        console.error(error);
        res.status(500).json({ error: 'An error occurred during processing.' });
    }
});

app.listen(PORT, () => {
    console.log(`Server running on http://localhost:${PORT}`);
});
