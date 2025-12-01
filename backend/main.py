from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os
import requests

# Configuración API Mercado Público
MP_API_BASE = "https://api.mercadopublico.cl/servicios/v1/Publico/Empresas/BuscarProveedor"
# Ideal: definir el ticket como variable de entorno
MP_TICKET = os.getenv("MP_TICKET", "F8537A18-6766-4DEF-9E59-426B4FEE2844")

app = FastAPI(
    title="ChileAcredita - Backend",
    description="API para buscar empresas y sus datos desde Mercado Público",
    version="0.1.0",
)

# CORS para que el index.html pueda llamar a este backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # en producción limita esto a tu dominio
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ====== MODELOS ======

class Empresa(BaseModel):
    nombre: str
    codigo: str


class BuscarEmpresaResponse(BaseModel):
    rut_busqueda: str
    cantidad: int
    empresas: List[Empresa]


# ====== LÓGICA DE CONSULTA ======

def consultar_mercadopublico_por_rut(rut: str) -> BuscarEmpresaResponse:
    """
    Llama a la API Pública de Empresas de Mercado Público
    y transforma la respuesta a un formato simple.
    """
    if not MP_TICKET or MP_TICKET == "CAMBIA_ESTE_TICKET":
        raise HTTPException(
            status_code=500,
            detail="El ticket de Mercado Público no está configurado en el backend.",
        )

    params = {
        "rutempresaproveedor": rut,
        "ticket": MP_TICKET,
    }

    try:
        resp = requests.get(MP_API_BASE, params=params, timeout=10)
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error conectando a Mercado Público: {e}")

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"Error de Mercado Público: {resp.text[:200]}",
        )

    data = resp.json()

    # La estructura puede variar; intentamos ser tolerantes:
    cantidad = data.get("Cantidad") or data.get("cantidad") or 0
    lista = (
        data.get("ListaEmpresas")
        or data.get("Empresas")
        or data.get("listaEmpresas")
        or []
    )

    empresas: List[Empresa] = []
    for e in lista:
        nombre = e.get("NombreEmpresa") or e.get("Nombre") or "Proveedor sin nombre"
        codigo = str(e.get("CodigoEmpresa") or e.get("Codigo") or "N/D")
        empresas.append(Empresa(nombre=nombre, codigo=codigo))

    # Si la API no trae "Cantidad", usamos len(lista)
    if not cantidad:
        cantidad = len(empresas)

    return BuscarEmpresaResponse(
        rut_busqueda=rut,
        cantidad=cantidad,
        empresas=empresas,
    )


# ====== ENDPOINTS ======

@app.get("/api/empresas/buscar", response_model=BuscarEmpresaResponse)
def buscar_empresa(rut: str):
    """
    Endpoint que recibe un RUT por querystring:
    GET /api/empresas/buscar?rut=70.017.820-K
    """
    rut = rut.strip()
    if not rut:
        raise HTTPException(status_code=400, detail="Debes indicar un RUT de empresa.")

    return consultar_mercadopublico_por_rut(rut)
