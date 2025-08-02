#!/bin/bash
# Script de instalación para el cifrador USB post-cuántico
# Funciona en Linux, macOS y Windows (con Git Bash/WSL)

echo "🔐 Instalador del Cifrador USB Post-Cuántico"
echo "============================================"

# Detectar sistema operativo
OS=$(uname -s)
echo "Sistema detectado: $OS"

# Función para instalar en Linux
install_linux() {
    echo "📦 Instalando dependencias para Linux..."
    
    # Actualizar repositorios
    if command -v apt-get &> /dev/null; then
        echo "Usando apt-get (Debian/Ubuntu)..."
        sudo apt-get update
        sudo apt-get install -y python3 python3-pip build-essential cmake ninja-build libssl-dev
    elif command -v yum &> /dev/null; then
        echo "Usando yum (RHEL/CentOS)..."
        sudo yum install -y python3 python3-pip gcc gcc-c++ cmake ninja-build openssl-devel
    elif command -v pacman &> /dev/null; then
        echo "Usando pacman (Arch)..."
        sudo pacman -S --noconfirm python python-pip base-devel cmake ninja openssl
    else
        echo "❌ Gestor de paquetes no soportado. Instala manualmente:"
        echo "   - Python 3.8+"
        echo "   - pip"
        echo "   - build-essential/gcc"
        echo "   - cmake"
        echo "   - ninja-build"
        echo "   - libssl-dev/openssl-devel"
        exit 1
    fi
}

# Función para instalar en macOS
install_macos() {
    echo "📦 Instalando dependencias para macOS..."
    
    # Verificar si Homebrew está instalado
    if ! command -v brew &> /dev/null; then
        echo "🍺 Homebrew no encontrado. Instalando..."
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    fi
    
    # Instalar dependencias
    brew install python cmake ninja openssl
    
    # Asegurar que usamos la versión correcta de Python
    if command -v python3 &> /dev/null; then
        PYTHON_CMD="python3"
    else
        PYTHON_CMD="python"
    fi
}

# Función para instalar en Windows (WSL/Git Bash)
install_windows() {
    echo "📦 Instalando dependencias para Windows..."
    echo "⚠️  Para Windows, recomendamos usar una de estas opciones:"
    echo "   1. WSL (Ubuntu en Windows)"
    echo "   2. Git Bash con Python instalado"
    echo "   3. PowerShell con Python y Visual Studio Build Tools"
    
    # Verificar si estamos en WSL
    if grep -q Microsoft /proc/version 2>/dev/null; then
        echo "🐧 WSL detectado. Usando instalación de Linux..."
        install_linux
        return
    fi
    
    echo "📋 Dependencias necesarias para Windows:"
    echo "   - Python 3.8+ (desde python.org o Microsoft Store)"
    echo "   - Visual Studio Build Tools o Visual Studio Community"
    echo "   - Git para Windows (opcional)"
    echo ""
    echo "⚡ Continuando con la instalación de paquetes Python..."
}

# Instalar según el sistema operativo
case "$OS" in
    "Linux")
        install_linux
        PYTHON_CMD="python3"
        ;;
    "Darwin")
        install_macos
        PYTHON_CMD="python3"
        ;;
    "MINGW"*|"CYGWIN"*|"MSYS"*)
        install_windows
        PYTHON_CMD="python"
        ;;
    *)
        echo "❌ Sistema operativo no soportado: $OS"
        echo "Este script funciona en Linux, macOS y Windows"
        exit 1
        ;;
esac

echo ""
echo "🐍 Instalando paquetes Python..."

# Actualizar pip
$PYTHON_CMD -m pip install --upgrade pip

# Instalar dependencias principales
echo "Instalando cryptography..."
$PYTHON_CMD -m pip install cryptography

echo "Instalando psutil..."
$PYTHON_CMD -m pip install psutil

# Instalar liboqs (el más complejo)
echo "🔐 Instalando liboqs-python..."
echo "Esto puede tomar varios minutos..."

# Intentar instalación directa primero
if $PYTHON_CMD -m pip install oqs; then
    echo "✅ liboqs-python instalado exitosamente"
else
    echo "⚠️  La instalación directa falló. Intentando compilar desde fuente..."
    
    # Crear directorio temporal
    TEMP_DIR=$(mktemp -d)
    cd "$TEMP_DIR"
    
    # Clonar e instalar liboqs
    echo "Descargando liboqs..."
    git clone https://github.com/open-quantum-safe/liboqs.git
    cd liboqs
    
    mkdir build && cd build
    cmake -GNinja -DCMAKE_INSTALL_PREFIX=/usr/local ..
    ninja
    
    if [[ "$OS" == "Linux" ]]; then
        sudo ninja install
    else
        ninja install
    fi
    
    cd "$TEMP_DIR"
    
    # Clonar e instalar liboqs-python
    echo "Descargando liboqs-python..."
    git clone https://github.com/open-quantum-safe/liboqs-python.git
    cd liboqs-python
    
    $PYTHON_CMD -m pip install .
    
    # Limpiar
    cd /
    rm -rf "$TEMP_DIR"
fi

echo ""
echo "🧪 Verificando instalación..."

# Verificar que todo funciona
$PYTHON_CMD -c "
import sys
try:
    import oqs
    print('✅ liboqs-python: OK')
    
    import cryptography
    print('✅ cryptography: OK')
    
    import psutil
    print('✅ psutil: OK')
    
    # Probar algoritmo post-cuántico
    kem = oqs.KeyEncapsulation('Kyber768')
    public_key = kem.generate_keypair()
    print('✅ Kyber768: OK')
    
    print('')
    print('🎉 ¡Instalación completada exitosamente!')
    print('Ya puedes ejecutar el cifrador USB.')
    
except ImportError as e:
    print(f'❌ Error de importación: {e}')
    print('Algunas dependencias no se instalaron correctamente.')
    sys.exit(1)
except Exception as e:
    print(f'❌ Error: {e}')
    sys.exit(1)
"

echo ""
echo "📋 INSTRUCCIONES DE USO:"
echo "1. Guarda el script principal como 'usb_crypto.py'"
echo "2. Ejecuta: $PYTHON_CMD usb_crypto.py"
echo "3. El programa detectará automáticamente tus USBs"
echo "4. Selecciona el algoritmo post-cuántico que prefieras"
echo ""
echo "🔐 Algoritmos post-cuánticos disponibles:"
echo "   - Kyber512, Kyber768, Kyber1024 (recomendados)"
echo "   - BIKE-L1, BIKE-L3"
echo ""
echo "⚠️  IMPORTANTE: Haz backup de tus datos antes de cifrar"
echo "✅ El cifrado es compatible entre Windows, macOS y Linux"