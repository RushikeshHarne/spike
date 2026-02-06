FROM nvidia/cuda:11.8.0-cudnn8-devel-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3.10 \
    python3-pip \
    git \
    wget \
    openbabel \
    autodock-vina \
    && rm -rf /var/lib/apt/lists/*

# Install Python packages (pin numpy<2.0 to avoid ProDy compilation issues)
RUN pip3 install --no-cache-dir "numpy<2.0"
RUN pip3 install --no-cache-dir \
    torch==2.0.1 \
    scipy \
    rdkit \
    biopython \
    e3nn \
    spyrmsd

# Clone and install DiffDock
WORKDIR /app
RUN git clone https://github.com/gcorso/DiffDock.git
WORKDIR /app/DiffDock

# Install requirements without ProDy (not needed for basic docking)
RUN sed -i '/prody/d' requirements.txt && \
    pip3 install --no-cache-dir -r requirements.txt

# Download DiffDock model weights
RUN mkdir -p workdir/default_model
RUN wget -q https://github.com/gcorso/DiffDock/releases/download/v1.0/diffdock_models.zip && \
    unzip -q diffdock_models.zip -d workdir/ && \
    rm diffdock_models.zip

# Copy pipeline script
WORKDIR /app
COPY pipeline.py /app/
COPY bridge.py /app/
COPY utils.py /app/

CMD ["python3", "pipeline.py"]
