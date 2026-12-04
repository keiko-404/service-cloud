CREATE TABLE IF NOT EXISTS expedientes (
 id uuid PRIMARY KEY, solicitud uuid UNIQUE NOT NULL, asunto varchar(160) NOT NULL,
 creado timestamptz NOT NULL DEFAULT now(), estado text NOT NULL DEFAULT 'REGISTRADO'
);
CREATE TABLE IF NOT EXISTS eventos (
 expediente uuid PRIMARY KEY REFERENCES expedientes(id), intentos integer NOT NULL DEFAULT 0,
 estado text NOT NULL DEFAULT 'PENDIENTE', disponible timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS eventos_disponibles ON eventos(disponible) WHERE estado='PENDIENTE';
