# Protocolo desenvolvido

## 3.1 Nome do protocolo

O protocolo é denominado **GreenCtl** (Greenhouse Control Protocol).

## 3.2 Cabeçalho (Header) do protocolo

O protocolo utiliza um cabeçalho fixo de 5 bytes, seguido de um payload em formato JSON para flexibilidade e fácil depuração.

### 3.2.1 Estrutura do cabeçalho

| Campo       | Tamanho (bytes) | Descrição                            | Exemplo     |
|-------------|-----------------|--------------------------------------|-------------|
| PROTO_ID    | 2               | Identificador mágico (0x4743 = "GC") | 0x47 0x43   |
| MSG_TYPE    | 1               | Tipo de mensagem                     | 0x01        |
| PAYLOAD_LEN | 2               | Comprimento do payload JSON (bytes)  | 0x00 0x2A   |

### 3.2.2 Representação gráfica do cabeçalho

| PROTO_ID (2) | MSG_TYPE (1) | PAYLOAD_LEN (2) |
|--------------|--------------|-----------------|
| 0x47  0x43   | 0x01         | 0x00  0x2A      |

## 3.3 Tipos de mensagem (MSG_TYPE)

| Código | Nome             | Direção                            | Descrição                        |
|--------|------------------|------------------------------------|----------------------------------|
| 0x01   | REGISTER         | Sensor/Atuador → Gerenciador       | Registro de componente           |
| 0x02   | REGISTER_OK      | Gerenciador → Sensor/Atuador       | Confirmação de registro          |
| 0x03   | SENSOR_DATA      | Sensor → Gerenciador               | Envio de leitura (a cada 1s)     |
| 0x04   | ACTUATOR_CMD     | Gerenciador → Atuador              | Ordem de ligar/desligar          |
| 0x05   | ACTUATOR_ACK     | Atuador → Gerenciador              | Confirmação de atuação           |
| 0x06   | CLIENT_QUERY     | Cliente → Gerenciador              | Solicitação de leitura de sensor |
| 0x07   | CLIENT_RESPONSE  | Gerenciador → Cliente              | Resposta com valor do sensor     |
| 0x08   | CONFIG_LIMITS    | Cliente → Gerenciador              | Configurar min/max de variável   |
| 0x09   | CONFIG_ACK       | Gerenciador → Cliente              | Confirmação de configuração      |

## 3.4 Formato das mensagens

Todas as mensagens seguem a estrutura:

```
[HEADER] + JSON("\n")
```

O JSON termina com `\n` para delimitar mensagens.

### 3.4.1 Mensagem REGISTER (0x01)

Usada por sensores e atuadores ao se conectarem.

```json
{
  "component_type": "sensor",   // "sensor" ou "actuator"
  "id": "TEMP_01",              // Identificador unico
  "unit": "celsius",            // Apenas para sensores
  "type": "temperature"         // temperature, soil_moisture, co2,
                                // aquecedor, resfriador, irrigacao, injetor
}
```

### 3.4.2 Mensagem REGISTER_OK (0x02)

Usado pelo Gerenciador para confirmar o register.

```json
{
  "status": "success",
  "message": "Component registered"
}
```

### 3.4.3 Mensagem SENSOR_DATA (0x03)

Enviada a cada 1 segundo por cada sensor.

```json
{
  "sensor_id": "TEMP_01",
  "value": 24.5,
  "timestamp": 1704067200
}
```

### 3.4.4 Mensagem ACTUATOR_CMD (0x04)

Enviada pelo gerenciador para controlar atuadores.

```json
{
  "actuator_id": "HEATER_01",
  "action": "ON",               // "ON" ou "OFF"
  "reason": "temperature_below_min"
}
```

### 3.4.5 Mensagem ACTUATOR_ACK (0x05)

Mensagem enviada pelo Atuador para confirmar o ACTUATOR_CMD.

```json
{
  "actuator_id": "HEATER_01",
  "status": "OK",
  "current_state": "ON"
}
```

### 3.4.6 Mensagem CLIENT_QUERY (0x06)

Mensagem enviada pelo cliente para solicitar as leituras dos sensores.

```json
{
  "sensor_id": "TEMP_01"
}
```

### 3.4.7 Mensagem CLIENT_RESPONSE (0x07)

Valores lidos pelos sensores e entregados pelo gerenciador ao cliente.

```json
{
  "sensor_id": "TEMP_01",
  "value": 24.5,
  "timestamp": 1704067200,
  "unit": "celsius"
}
```

### 3.4.8 Mensagem CONFIG_LIMITS (0x08)

Mensagem enviada pelo cliente para o gerenciador indicando que quer configurar os limites da estufa inteligente.

```json
{
  "variable": "temperature",    // temperature, soil_moisture, co2
  "min_value": 18.0,
  "max_value": 26.0,
  "unit": "celsius"
}
```

### 3.4.9 Mensagem CONFIG_ACK (0x09)

Mensagem enviada pelo gerenciador ao cliente confirmando a configuração dos limites.

```json
{
  "status": "success",
  "variable": "temperature",
  "min_value": 18.0,
  "max_value": 26.0
}
```

## 3.5 Diagramas de sequência

Os seguintes diagramas mostram a sequência de mensagens trocadas entre os componentes do sistema para cada ação necessária, conforme os requisitos funcionais da aplicação.

### 3.5.1 Registro de sensores (Requisitos 1.1 e 1.2)

O sensor deve se conectar ao Gerenciador e se identificar com um identificador único.

```
Sensor Temp                          Gerenciador
    |                                     |
    |-- REGISTER (ID=Temp1, Type=TEMPERATURE) -->|
    |                          [Armazena ID Temp1 como sensor ativo]
    |<---------- REGISTER_OK ------------|
    |                                     |
```

### 3.5.2 Registro de atuadores (Requisitos 2.1 e 2.2)

Os atuadores devem se conectar ao Gerenciador e se identificar com um identificador único.

```
Atuador (Aquecedor)                  Gerenciador
    |                                     |
    |-- REGISTER (ID=Heat1, Type=HEATER) -->|
    |                          [Armazena ID Heat1 como atuador ativo]
    |<---------- REGISTER_OK ------------|
    |                                     |
```

### 3.5.3 Envio periódico de dados e controle automático (Requisitos 1.3 e 3.3)

A cada 1 segundo, os sensores enviam suas leituras ao Gerenciador. O Gerenciador compara os valores recebidos com os limites configurados e aciona ou desliga os atuadores quando necessário.

```
Sensor Temp           Gerenciador                  Atuador
    |                      |                           |
    |  [A cada 1 segundo]  |                           |
    |-- SENSOR_DATA (temp, ID) -->|                    |
    |                      |                           |
    |              [fora do limite e atuador desligado]|
    |                      |-- ACTUATOR_CMD (ID, STATE=ON) -->|
    |                      |<-- ACTUATOR_ACK (STATUS=OK) ----|
    |                      |                           |
    |              [dentro do limite e atuador ligado] |
    |                      |-- ACTUATOR_CMD (ID, STATE=OFF) ->|
    |                      |<-- ACTUATOR_ACK (STATUS=OK) ----|
    |                      |                           |
```

### 3.5.4 Consulta do cliente (Requisitos 3.4 e 4)

O cliente pode requisitar ao Gerenciador a última leitura de qualquer sensor do sistema.

```
Cliente                  Gerenciador         Sensor Temp
    |                        |                    |
    |-- CLIENT_QUERY (GET_LAST_READING, SensorID) -->|
    |<-- CLIENT_RESPONSE (VALUE, TIMESTAMP) ---------|
    |                        |                    |
```

### 3.5.5 Configuração de limites pelo cliente (Requisitos 3.3 e 4)

O cliente pode configurar os valores mínimo e máximo para cada variável controlada na estufa (temperatura, umidade do solo e nível de CO2). O Gerenciador armazena esses limites e os utiliza para decidir quando ligar ou desligar os atuadores.

```
Cliente                             Gerenciador
    |                                    |
    |-- CONFIG_LIMITS (VARIABLE, MIN, MAX) -->|
    |                       [Salva limites mínimo e máximo recebidos]
    |<-- CONFIG_ACK (STATUS, VARIABLE, MIN, MAX) --|
    |                                    |
```
