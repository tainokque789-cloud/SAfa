# -*- coding: utf-8 -*-
"""Roteiro do video principal (MODO DE CONTINGENCIA: nenhum roteiro do usuario
foi fornecido nesta sessao; historia original do estudio).

Titulo interno: "Bibo e a Estrela Perdida" — payoff-first (gancho 0-3 s),
arco completo, moral no fechamento. Cada linha = 1 fala de narracao,
1 cena (corte a cada ~linha) e 1 cartao de legenda.

Convencoes de cena (engine.cpp):
 sky: 0=dia 1=entardecer 2=noite 3=amanhecer
 charMode: 0 idle, 1 andar, 2 acenar, 3 comemorar/pular, 4 carregar estrela, 5 dormir
 starMode: 0 oculta, 1 no chao a frente (fraca), 2 carregada, 3 ascensao, 4 ponto fixo no ceu
 yaw: forward=(sin yaw, cos yaw); charP = (x,z) no chao do mundo.
"""

LINES = [
    dict(
        text="Ele encontrou a estrela perdida — e o vale inteiro brilhou de novo!",
        sky=2, charMode=2, starMode=4,
        charP0=(0.8, 0.2), charP1=(0.8, 0.2), yaw0=-2.96, yaw1=-2.90,
        camP0=(3.0, 2.6, 8.2), camT0=(-0.8, 3.0, -2.0),
        camP1=(2.4, 2.3, 7.0), camT1=(-1.0, 3.8, -2.0),
        sfx="sparkle",
    ),
    dict(
        text="Mas, minutos antes, o céu estava escuro... e ninguém acreditava no pequeno Bibo.",
        sky=2, charMode=0, starMode=0,
        charP0=(0.8, 0.2), charP1=(0.8, 0.2), yaw0=0.64, yaw1=0.55,
        camP0=(2.6, 1.7, 3.4), camT0=(0.8, 1.3, 0.2),
        camP1=(2.2, 1.55, 2.9), camT1=(0.8, 1.25, 0.2),
    ),
    dict(
        text="Bibo era um robôzinho curioso, que juntava luzes caídas no quintal da vila.",
        sky=2, charMode=1, starMode=0,
        charP0=(0.8, 0.2), charP1=(3.2, 1.8), yaw0=0.98, yaw1=0.98,
        camP0=(-3.8, 2.6, 4.8), camT0=(1.2, 1.2, 0.8),
        camP1=(-1.5, 2.2, 5.6), camT1=(2.2, 1.2, 1.4),
    ),
    dict(
        text="Naquela noite, uma estrela cadente pousou no campo — apagada, triste e sem brilho.",
        sky=2, charMode=1, starMode=1,
        charP0=(3.2, 1.8), charP1=(6.3, 4.0), yaw0=0.94, yaw1=0.94,
        camP0=(8.6, 2.6, -2.2), camT0=(3.6, 1.1, 2.3),
        camP1=(10.2, 3.0, -0.6), camT1=(5.9, 1.1, 3.8),
    ),
    dict(
        text="A vila inteira duvidou: robô não tem coração... ele nunca acenderia coisa nenhuma!",
        sky=2, charMode=0, starMode=1,
        charP0=(6.3, 4.0), charP1=(6.3, 4.0), yaw0=-2.16, yaw1=-2.05,
        camP0=(8.8, 2.2, 1.2), camT0=(6.3, 1.3, 4.0),
        camP1=(8.2, 2.0, 1.8), camT1=(6.3, 1.25, 4.0),
    ),
    dict(
        text="Bibo não discutiu. Ele abraçou a estrelinha, cantou baixinho e esperou o sol nascer.",
        sky=3, charMode=4, starMode=2,
        charP0=(6.3, 4.0), charP1=(6.3, 4.0), yaw0=1.75, yaw1=1.70,
        camP0=(3.8, 2.0, 7.6), camT0=(6.3, 1.4, 4.0),
        camP1=(4.4, 2.2, 6.8), camT1=(6.3, 1.45, 4.0),
        sfx="dawn",
    ),
    dict(
        text="Ao primeiro raio de luz, a estrela pulou dos seus braços... e subiu, subiu, subiu!",
        sky=0, charMode=3, starMode=3,
        charP0=(6.3, 4.0), charP1=(6.3, 4.0), yaw0=1.75, yaw1=1.65,
        camP0=(3.6, 2.1, 8.4), camT0=(6.2, 1.7, 3.9),
        camP1=(3.0, 2.5, 9.2), camT1=(7.0, 4.8, 2.6),
        sfx="whoosh",
    ),
    dict(
        text="O céu se encheu de cor, a vila acordou em festa — e Bibo sorriu, de olhos piscando.",
        sky=0, charMode=2, starMode=4,
        charP0=(6.3, 4.0), charP1=(6.3, 4.0), yaw0=0.62, yaw1=0.55,
        camP0=(9.5, 2.8, 8.5), camT0=(5.5, 3.2, 2.5),
        camP1=(8.0, 2.6, 9.5), camT1=(5.8, 3.6, 2.8),
        sfx="chime",
    ),
    dict(
        text="Moral: quem guarda a luz dos outros... nunca fica no escuro.",
        sky=1, charMode=0, starMode=4,
        charP0=(6.3, 4.0), charP1=(6.3, 4.0), yaw0=-0.04, yaw1=-0.10,
        camP0=(7.5, 2.6, 10.5), camT0=(5.8, 3.0, 3.2),
        camP1=(6.5, 3.2, 12.5), camT1=(5.5, 3.4, 2.8),
    ),
]
