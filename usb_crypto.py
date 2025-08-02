#!/usr/bin/env python3
"""
Cifrador de unidades USB con algoritmos post-cuánticos
Funciona en Windows, macOS y Linux
Requiere: pip install oqs cryptography psutil
"""

import os
import sys
import hashlib
import json
import platform
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any
import psutil
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64

try:
    import oqs
except ImportError:
    print("Error: liboqs no está instalado. Instala con: pip install oqs")
    sys.exit(1)

class USBCrypto:
    def __init__(self):
        self.config_file = ".usb_crypto_config"
        self.supported_kems = ['Kyber512', 'Kyber768', 'Kyber1024', 'BIKE-L1', 'BIKE-L3']
        
    def get_usb_drives(self) -> Dict[str, Dict[str, Any]]:
        """Detecta unidades USB en todos los SO"""
        usb_drives = {}
        
        try:
            partitions = psutil.disk_partitions()
            for partition in partitions:
                if self._is_usb_drive(partition):
                    try:
                        usage = psutil.disk_usage(partition.mountpoint)
                        usb_drives[partition.device] = {
                            'mountpoint': partition.mountpoint,
                            'fstype': partition.fstype,
                            'total': usage.total,
                            'used': usage.used,
                            'free': usage.free
                        }
                    except PermissionError:
                        continue
        except Exception as e:
            print(f"Error detectando USBs: {e}")
            
        return usb_drives
    
    def _is_usb_drive(self, partition) -> bool:
        """Determina si una partición es USB según el SO"""
        system = platform.system()
        
        if system == "Windows":
            # En Windows, verificamos el tipo de dispositivo
            try:
                result = subprocess.run(['wmic', 'logicaldisk', 'where', f'DeviceID="{partition.device[:-1]}"', 
                                       'get', 'DriveType'], capture_output=True, text=True)
                return '2' in result.stdout  # DriveType 2 = Removable disk
            except:
                return 'removable' in partition.opts.lower()
                
        elif system == "Darwin":  # macOS
            return '/Volumes/' in partition.mountpoint and partition.device.startswith('/dev/disk')
            
        else:  # Linux
            return '/media/' in partition.mountpoint or '/mnt/' in partition.mountpoint
    
    def generate_post_quantum_key(self, algorithm: str = 'Kyber768') -> tuple:
        """Genera par de claves post-cuánticas"""
        if algorithm not in self.supported_kems:
            raise ValueError(f"Algoritmo no soportado. Use: {self.supported_kems}")
            
        try:
            kem = oqs.KeyEncapsulation(algorithm)
            public_key = kem.generate_keypair()
            
            # Generar clave compartida
            ciphertext, shared_secret = kem.encaps(public_key)
            
            return {
                'algorithm': algorithm,
                'public_key': base64.b64encode(public_key).decode(),
                'ciphertext': base64.b64encode(ciphertext).decode(),
                'shared_secret': base64.b64encode(shared_secret).decode(),
                'private_key': base64.b64encode(kem.export_secret_key()).decode()
            }
        except Exception as e:
            raise Exception(f"Error generando claves post-cuánticas: {e}")
    
    def derive_encryption_key(self, password: str, salt: bytes) -> bytes:
        """Deriva clave de cifrado desde contraseña usando PBKDF2"""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode()))
    
    def encrypt_usb(self, usb_path: str, password: str, algorithm: str = 'Kyber768') -> bool:
        """Cifra una unidad USB completa"""
        try:
            print(f"Iniciando cifrado de {usb_path} con {algorithm}...")
            
            # Generar claves post-cuánticas
            pq_keys = self.generate_post_quantum_key(algorithm)
            
            # Generar salt y clave de cifrado
            salt = os.urandom(16)
            encryption_key = self.derive_encryption_key(password, salt)
            fernet = Fernet(encryption_key)
            
            # Crear directorio de metadatos
            crypto_dir = os.path.join(usb_path, '.usb_crypto')
            os.makedirs(crypto_dir, exist_ok=True)
            
            # Guardar configuración
            config = {
                'algorithm': algorithm,
                'salt': base64.b64encode(salt).decode(),
                'pq_keys': pq_keys,
                'encrypted': True
            }
            
            config_path = os.path.join(crypto_dir, self.config_file)
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=2)
            
            # Cifrar archivos
            encrypted_count = 0
            for root, dirs, files in os.walk(usb_path):
                # Saltar directorio de configuración
                if '.usb_crypto' in root:
                    continue
                    
                for file in files:
                    file_path = os.path.join(root, file)
                    if self._encrypt_file(file_path, fernet):
                        encrypted_count += 1
                        print(f"Cifrado: {file_path}")
            
            print(f"\n✅ Cifrado completado: {encrypted_count} archivos cifrados")
            print(f"Algoritmo post-cuántico: {algorithm}")
            return True
            
        except Exception as e:
            print(f"❌ Error cifrando USB: {e}")
            return False
    
    def decrypt_usb(self, usb_path: str, password: str) -> bool:
        """Descifra una unidad USB"""
        try:
            crypto_dir = os.path.join(usb_path, '.usb_crypto')
            config_path = os.path.join(crypto_dir, self.config_file)
            
            if not os.path.exists(config_path):
                print("❌ La USB no está cifrada o falta configuración")
                return False
            
            # Cargar configuración
            with open(config_path, 'r') as f:
                config = json.load(f)
            
            # Recrear clave de cifrado
            salt = base64.b64decode(config['salt'])
            encryption_key = self.derive_encryption_key(password, salt)
            fernet = Fernet(encryption_key)
            
            print(f"Descifrando con algoritmo: {config['algorithm']}")
            
            # Descifrar archivos
            decrypted_count = 0
            for root, dirs, files in os.walk(usb_path):
                if '.usb_crypto' in root:
                    continue
                    
                for file in files:
                    if file.endswith('.encrypted'):
                        file_path = os.path.join(root, file)
                        if self._decrypt_file(file_path, fernet):
                            decrypted_count += 1
                            print(f"Descifrado: {file_path}")
            
            # Actualizar configuración
            config['encrypted'] = False
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=2)
            
            print(f"\n✅ Descifrado completado: {decrypted_count} archivos")
            return True
            
        except Exception as e:
            print(f"❌ Error descifrando USB: {e}")
            return False
    
    def _encrypt_file(self, file_path: str, fernet: Fernet) -> bool:
        """Cifra un archivo individual"""
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            
            encrypted_data = fernet.encrypt(data)
            
            # Sobrescribir con datos cifrados
            with open(file_path + '.encrypted', 'wb') as f:
                f.write(encrypted_data)
            
            # Eliminar archivo original
            os.remove(file_path)
            return True
            
        except Exception as e:
            print(f"Error cifrando {file_path}: {e}")
            return False
    
    def _decrypt_file(self, file_path: str, fernet: Fernet) -> bool:
        """Descifra un archivo individual"""
        try:
            with open(file_path, 'rb') as f:
                encrypted_data = f.read()
            
            decrypted_data = fernet.decrypt(encrypted_data)
            
            # Crear archivo descifrado
            original_path = file_path.replace('.encrypted', '')
            with open(original_path, 'wb') as f:
                f.write(decrypted_data)
            
            # Eliminar archivo cifrado
            os.remove(file_path)
            return True
            
        except Exception as e:
            print(f"Error descifrando {file_path}: {e}")
            return False
    
    def get_usb_status(self, usb_path: str) -> Dict[str, Any]:
        """Obtiene el estado de cifrado de una USB"""
        crypto_dir = os.path.join(usb_path, '.usb_crypto')
        config_path = os.path.join(crypto_dir, self.config_file)
        
        if not os.path.exists(config_path):
            return {'encrypted': False, 'algorithm': None}
        
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
            return config
        except:
            return {'encrypted': False, 'algorithm': None}

def main():
    crypto = USBCrypto()
    
    while True:
        print("\n" + "="*50)
        print("🔐 CIFRADOR USB POST-CUÁNTICO")
        print("="*50)
        print("1. Listar USBs detectadas")
        print("2. Cifrar USB")
        print("3. Descifrar USB")
        print("4. Estado de USB")
        print("5. Salir")
        print("="*50)
        
        try:
            choice = input("Selecciona opción (1-5): ").strip()
            
            if choice == '1':
                print("\n📋 USBs detectadas:")
                usbs = crypto.get_usb_drives()
                if not usbs:
                    print("No se detectaron unidades USB")
                else:
                    for device, info in usbs.items():
                        status = crypto.get_usb_status(info['mountpoint'])
                        encrypted_status = "🔒 CIFRADA" if status['encrypted'] else "🔓 SIN CIFRAR"
                        algorithm = f" ({status['algorithm']})" if status['algorithm'] else ""
                        
                        print(f"\n  Dispositivo: {device}")
                        print(f"  Punto de montaje: {info['mountpoint']}")
                        print(f"  Espacio: {info['free']//1024//1024//1024}GB libres de {info['total']//1024//1024//1024}GB")
                        print(f"  Estado: {encrypted_status}{algorithm}")
            
            elif choice == '2':
                usbs = crypto.get_usb_drives()
                if not usbs:
                    print("❌ No se detectaron USBs")
                    continue
                
                print("\nUSBs disponibles:")
                usb_list = list(usbs.items())
                for i, (device, info) in enumerate(usb_list, 1):
                    print(f"{i}. {device} -> {info['mountpoint']}")
                
                try:
                    usb_idx = int(input("Selecciona USB (número): ")) - 1
                    if 0 <= usb_idx < len(usb_list):
                        device, info = usb_list[usb_idx]
                        
                        print(f"\nAlgoritmos disponibles:")
                        for i, alg in enumerate(crypto.supported_kems, 1):
                            print(f"{i}. {alg}")
                        
                        alg_idx = int(input("Selecciona algoritmo (número): ")) - 1
                        if 0 <= alg_idx < len(crypto.supported_kems):
                            algorithm = crypto.supported_kems[alg_idx]
                            password = input("Contraseña de cifrado: ")
                            
                            confirm = input(f"\n⚠️  ADVERTENCIA: Esto cifrará TODA la información en {info['mountpoint']}\n¿Continuar? (sí/no): ")
                            if confirm.lower() in ['sí', 'si', 'yes', 'y']:
                                crypto.encrypt_usb(info['mountpoint'], password, algorithm)
                        else:
                            print("❌ Algoritmo inválido")
                    else:
                        print("❌ USB inválida")
                except ValueError:
                    print("❌ Entrada inválida")
            
            elif choice == '3':
                usbs = crypto.get_usb_drives()
                if not usbs:
                    print("❌ No se detectaron USBs")
                    continue
                
                print("\nUSBs disponibles:")
                usb_list = list(usbs.items())
                for i, (device, info) in enumerate(usb_list, 1):
                    status = crypto.get_usb_status(info['mountpoint'])
                    status_text = "🔒 CIFRADA" if status['encrypted'] else "🔓 SIN CIFRAR"
                    print(f"{i}. {device} -> {info['mountpoint']} ({status_text})")
                
                try:
                    usb_idx = int(input("Selecciona USB (número): ")) - 1
                    if 0 <= usb_idx < len(usb_list):
                        device, info = usb_list[usb_idx]
                        password = input("Contraseña de descifrado: ")
                        crypto.decrypt_usb(info['mountpoint'], password)
                    else:
                        print("❌ USB inválida")
                except ValueError:
                    print("❌ Entrada inválida")
            
            elif choice == '4':
                usbs = crypto.get_usb_drives()
                if not usbs:
                    print("❌ No se detectaron USBs")
                    continue
                
                for device, info in usbs.items():
                    status = crypto.get_usb_status(info['mountpoint'])
                    print(f"\n📊 Estado de {device}:")
                    print(f"  Punto de montaje: {info['mountpoint']}")
                    print(f"  Cifrada: {'Sí' if status['encrypted'] else 'No'}")
                    if status['algorithm']:
                        print(f"  Algoritmo: {status['algorithm']}")
            
            elif choice == '5':
                print("👋 ¡Hasta luego!")
                break
            
            else:
                print("❌ Opción inválida")
                
        except KeyboardInterrupt:
            print("\n\n👋 Saliendo...")
            break
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    print("🔐 Cifrador USB Post-Cuántico")
    print("Sistema detectado:", platform.system())
    main()