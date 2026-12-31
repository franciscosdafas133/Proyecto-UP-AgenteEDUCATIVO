export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: "17.1"
  }
  public: {
    Tables: {
      foto_metricas: {
        Row: {
          id: string
          curso_id: string | null
          user_id: string | null
          comprobante: string
          estado: string
          errores: Json
          de_prueba: boolean
          creado: string
        }
        Insert: {
          id?: string
          curso_id?: string | null
          user_id?: string | null
          comprobante: string
          estado: string
          errores?: Json
          de_prueba?: boolean
          creado?: string
        }
        Update: Partial<Database["public"]["Tables"]["foto_metricas"]["Insert"]>
        Relationships: []
      }
      secciones: {
        Row: { id: string; curso_id: string; nombre: string; docente_id: string }
        Insert: { id?: string; curso_id: string; nombre: string; docente_id: string }
        Update: Partial<Database["public"]["Tables"]["secciones"]["Insert"]>
        Relationships: [{
          foreignKeyName: "secciones_curso_id_fkey"
          columns: ["curso_id"]
          isOneToOne: false
          referencedRelation: "cursos"
          referencedColumns: ["id"]
        }]
      }
      matriculas: {
        Row: { seccion_id: string; correo: string; user_id: string | null }
        Insert: { seccion_id: string; correo: string; user_id?: string | null }
        Update: Partial<Database["public"]["Tables"]["matriculas"]["Insert"]>
        Relationships: [{
          foreignKeyName: "matriculas_seccion_id_fkey"
          columns: ["seccion_id"]
          isOneToOne: false
          referencedRelation: "secciones"
          referencedColumns: ["id"]
        }]
      }
      quiz_intentos: {
        Row: {
          id: string
          user_id: string
          curso_id: string
          titulo: string
          estado: Json
          version: number
          terminado: boolean
          de_prueba: boolean
          creado: string
          actualizado: string
        }
        Insert: {
          id?: string
          user_id: string
          curso_id: string
          titulo: string
          estado: Json
          version?: number
          terminado?: boolean
          de_prueba?: boolean
          creado?: string
          actualizado?: string
        }
        Update: Partial<Database["public"]["Tables"]["quiz_intentos"]["Insert"]>
        Relationships: []
      }
      cursos: {
        Row: {
          fin_semestre: string
          id: string
          nombre: string
          version_material: string
        }
        ComputedFields: never
        Insert: {
          fin_semestre: string
          id?: string
          nombre: string
          version_material: string
        }
        Update: {
          fin_semestre?: string
          id?: string
          nombre?: string
          version_material?: string
        }
        Relationships: []
      }
      etiquetas: {
        Row: {
          creado: string
          detalle: string | null
          fuera_material: boolean
          modelo: string | null
          modo: string | null
          resuelto: boolean | null
          tema_id: string | null
          tipo_error: string | null
          turno_id: string
          validado: boolean | null
          validado_en: string | null
          vector: Json | null
        }
        ComputedFields: never
        Insert: {
          creado?: string
          detalle?: string | null
          fuera_material?: boolean
          modelo?: string | null
          modo?: string | null
          resuelto?: boolean | null
          tema_id?: string | null
          tipo_error?: string | null
          turno_id: string
          validado?: boolean | null
          validado_en?: string | null
          vector?: Json | null
        }
        Update: {
          creado?: string
          detalle?: string | null
          fuera_material?: boolean
          modelo?: string | null
          modo?: string | null
          resuelto?: boolean | null
          tema_id?: string | null
          tipo_error?: string | null
          turno_id?: string
          validado?: boolean | null
          validado_en?: string | null
          vector?: Json | null
        }
        Relationships: [
          {
            foreignKeyName: "etiquetas_tema_id_fkey"
            columns: ["tema_id"]
            isOneToOne: false
            referencedRelation: "temas"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "etiquetas_turno_id_fkey"
            columns: ["turno_id"]
            isOneToOne: true
            referencedRelation: "turnos"
            referencedColumns: ["id"]
          },
        ]
      }
      perfiles: {
        Row: {
          consentimiento_en: string | null
          consentimiento_version: string | null
          es_demo: boolean
          rol: string
          seccion: string | null
          user_id: string
        }
        ComputedFields: never
        Insert: {
          consentimiento_en?: string | null
          consentimiento_version?: string | null
          es_demo?: boolean
          rol?: string
          seccion?: string | null
          user_id: string
        }
        Update: {
          consentimiento_en?: string | null
          consentimiento_version?: string | null
          es_demo?: boolean
          rol?: string
          seccion?: string | null
          user_id?: string
        }
        Relationships: []
      }
      practica_bancos: {
        Row: {
          contenido: Json
          creado: string
          curso_id: string
          huella: string
          id: string
          origen: string
          tema: string
        }
        Insert: {
          contenido: Json
          creado?: string
          curso_id: string
          huella: string
          id?: string
          origen?: string
          tema: string
        }
        Update: {
          contenido?: Json
          creado?: string
          curso_id?: string
          huella?: string
          id?: string
          origen?: string
          tema?: string
        }
        Relationships: []
      }
      practica_eventos: {
        Row: {
          accion: string
          caso: number
          clasificador: string | null
          creado: string
          fase: string
          id: number
          ms: number | null
          nivel: number
          practica_id: string
          rama: string | null
          resultado: string | null
          revelo: boolean
          texto_anonimizado: string | null
        }
        Insert: {
          accion: string
          caso?: number
          clasificador?: string | null
          creado?: string
          fase: string
          ms?: number | null
          nivel?: number
          practica_id: string
          rama?: string | null
          resultado?: string | null
          revelo?: boolean
          texto_anonimizado?: string | null
        }
        Update: {
          accion?: string
          caso?: number
          clasificador?: string | null
          creado?: string
          fase?: string
          ms?: number | null
          nivel?: number
          practica_id?: string
          rama?: string | null
          resultado?: string | null
          revelo?: boolean
          texto_anonimizado?: string | null
        }
        Relationships: []
      }
      practicas: {
        Row: {
          actualizado: string
          banco_id: string
          creado: string
          curso_id: string
          de_demo: boolean
          de_docente: boolean
          estado: Json
          id: string
          tema: string
          terminado: boolean
          user_id: string
          version: number
        }
        Insert: {
          actualizado?: string
          banco_id: string
          creado?: string
          curso_id: string
          de_demo?: boolean
          de_docente?: boolean
          estado: Json
          id?: string
          tema: string
          terminado?: boolean
          user_id: string
          version?: number
        }
        Update: {
          actualizado?: string
          banco_id?: string
          creado?: string
          curso_id?: string
          de_demo?: boolean
          de_docente?: boolean
          estado?: Json
          id?: string
          tema?: string
          terminado?: boolean
          user_id?: string
          version?: number
        }
        Relationships: []
      }
      pruebas: {
        Row: {
          actualizado: string
          estado: NonNullable<Json>
          sesion_id: string
          version: number
        }
        ComputedFields: never
        Insert: {
          actualizado?: string
          estado: NonNullable<Json>
          sesion_id: string
          version?: number
        }
        Update: {
          actualizado?: string
          estado?: NonNullable<Json>
          sesion_id?: string
          version?: number
        }
        Relationships: [
          {
            foreignKeyName: "pruebas_sesion_id_fkey"
            columns: ["sesion_id"]
            isOneToOne: true
            referencedRelation: "sesiones"
            referencedColumns: ["id"]
          },
        ]
      }
      sesiones: {
        Row: {
          curso_id: string
          de_demo: boolean
          de_docente: boolean
          id: string
          inicio: string
          user_id: string
        }
        ComputedFields: never
        Insert: {
          curso_id: string
          de_demo?: boolean
          de_docente?: boolean
          id?: string
          inicio?: string
          user_id: string
        }
        Update: {
          curso_id?: string
          de_demo?: boolean
          de_docente?: boolean
          id?: string
          inicio?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "sesiones_curso_id_fkey"
            columns: ["curso_id"]
            isOneToOne: false
            referencedRelation: "cursos"
            referencedColumns: ["id"]
          },
        ]
      }
      temas: {
        Row: {
          curso_id: string
          id: string
          paginas: string | null
          tema: string
          unidad: string
        }
        ComputedFields: never
        Insert: {
          curso_id: string
          id?: string
          paginas?: string | null
          tema: string
          unidad: string
        }
        Update: {
          curso_id?: string
          id?: string
          paginas?: string | null
          tema?: string
          unidad?: string
        }
        Relationships: [
          {
            foreignKeyName: "temas_curso_id_fkey"
            columns: ["curso_id"]
            isOneToOne: false
            referencedRelation: "cursos"
            referencedColumns: ["id"]
          },
        ]
      }
      turnos: {
        Row: {
          creado: string
          id: string
          latencia_ms: number | null
          politica: string | null
          valoracion: number | null
          paginas_recuperadas: NonNullable<Json>
          pregunta_id: string | null
          rol: string
          sesion_id: string
          texto_anonimizado: string | null
          version: string | null
        }
        ComputedFields: never
        Insert: {
          creado?: string
          id?: string
          latencia_ms?: number | null
          politica?: string | null
          valoracion?: number | null
          paginas_recuperadas?: NonNullable<Json>
          pregunta_id?: string | null
          rol: string
          sesion_id: string
          texto_anonimizado?: string | null
          version?: string | null
        }
        Update: {
          creado?: string
          id?: string
          latencia_ms?: number | null
          politica?: string | null
          valoracion?: number | null
          paginas_recuperadas?: NonNullable<Json>
          pregunta_id?: string | null
          rol?: string
          sesion_id?: string
          texto_anonimizado?: string | null
          version?: string | null
        }
        Relationships: [
          {
            foreignKeyName: "turnos_pregunta_fkey"
            columns: ["sesion_id", "pregunta_id"]
            isOneToOne: false
            referencedRelation: "turnos"
            referencedColumns: ["sesion_id", "id"]
          },
          {
            foreignKeyName: "turnos_sesion_id_fkey"
            columns: ["sesion_id"]
            isOneToOne: false
            referencedRelation: "sesiones"
            referencedColumns: ["id"]
          },
        ]
      }
      uso_chat: {
        Row: {
          creado: string
          id: number
          user_id: string
        }
        ComputedFields: never
        Insert: {
          creado?: string
          id?: never
          user_id: string
        }
        Update: {
          creado?: string
          id?: never
          user_id?: string
        }
        Relationships: []
      }
      // Datos de prueba de la sala del docente (20261209100000): qué filas creó el interruptor.
      datos_prueba: {
        Row: { tabla: string; id: string; creado: string; docente_id: string | null }
        Insert: { tabla: string; id: string; creado?: string; docente_id?: string | null }
        Update: Partial<Database["public"]["Tables"]["datos_prueba"]["Insert"]>
        Relationships: []
      }
      // Intentos bloqueados (20261220110000): sin texto del estudiante; solo el servidor inserta.
      intentos_seguridad: {
        Row: {
          categoria: string | null
          creado: string
          id: number
          ruta: string
          seccion_id: string | null
          tipo: string
          usuario_hash: string | null
        }
        ComputedFields: never
        Insert: {
          categoria?: string | null
          creado?: string
          id?: never
          ruta: string
          seccion_id?: string | null
          tipo: string
          usuario_hash?: string | null
        }
        Update: {
          categoria?: string | null
          creado?: string
          id?: never
          ruta?: string
          seccion_id?: string | null
          tipo?: string
          usuario_hash?: string | null
        }
        Relationships: []
      }
      alias_alumno: {
        Row: { id: number; correo: string; nombre: string; apellido: string; codigo: string; creado: string }
        Insert: { id?: never; correo: string; nombre: string; apellido: string; codigo: string; creado?: string }
        Update: Partial<Database["public"]["Tables"]["alias_alumno"]["Insert"]>
        Relationships: []
      }
      sugerencias: {
        Row: {
          id: string
          creado: string
          user_id: string
          pantalla: string
          texto: string
          turno_id: string | null
          quiz_id: string | null
          pregunta_id: string | null
          practica_id: string | null
          tema: string | null
          solicitud_clave: string | null
          de_demo: boolean
        }
        Insert: {
          id?: string
          creado?: string
          user_id: string
          pantalla: string
          texto: string
          turno_id?: string | null
          quiz_id?: string | null
          pregunta_id?: string | null
          practica_id?: string | null
          tema?: string | null
          solicitud_clave?: string | null
          de_demo?: boolean
        }
        Update: Partial<Database["public"]["Tables"]["sugerencias"]["Insert"]>
        Relationships: []
      }
      refuerzos: {
        Row: { id: string; seccion_id: string; tema: string; fecha: string; formas: string[]; creado: string }
        // La fecha la pone la base, y lo guardado no se cambia.
        Insert: { seccion_id: string; tema: string; formas: string[] }
        Update: Record<string, never>
        Relationships: []
      }
      prueba_revision: {
        Row: {
          docente: string; parte: string; item: string; contenido: string | null; diseno: string | null
          comentario: string; actualizado: string
        }
        // La docente la pone la base (auth.uid()): nadie escribe por otra.
        Insert: {
          parte: string; item: string; contenido?: string | null; diseno?: string | null; comentario?: string
          actualizado?: string
        }
        Update: { contenido?: string | null; diseno?: string | null; comentario?: string; actualizado?: string }
        Relationships: []
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      alias_de_alumnos: {
        Args: { p_correos: string[]; p_seccion?: string }
        Returns: { correo: string; nombre: string; apellido: string; codigo: string }[]
      }
      exigir_inscrito: { Args: Record<PropertyKey, never>; Returns: undefined }
      fotos_docente: {
        Args: { p_dias?: number; p_incluir_demo?: boolean; p_seccion?: string }
        Returns: { estado: string; total: number }[]
      }
      foto_errores_docente: {
        Args: { p_dias?: number; p_incluir_demo?: boolean; p_seccion?: string }
        Returns: { tema: string; tipo: string; total: number }[]
      }
      activos_quiz_docente: {
        Args: { p_dias?: number; p_incluir_demo?: boolean; p_seccion?: string }
        Returns: { alumno: string }[]
      }
      quiz_practico_docente: {
        Args: { p_dias?: number; p_incluir_demo?: boolean; p_seccion?: string }
        Returns: {
          tema: string
          formato: string
          tipo_error: string
          presentados: number
          respondidos: number
          omitidos: number
          con_descuento: number
          puntos: number
          maximo: number
        }[]
      }
      borrar_mis_datos: { Args: Record<PropertyKey, never>; Returns: number }
      conversaciones_docente: {
        Args: { p_seccion?: string }
        Returns: {
          alumno: string
          inicio: string
          preview: string
          sesion_id: string
          turnos: number
        }[]
      }
      guardar_prueba: {
        Args: { p_estado: Json; p_sesion: string; p_version?: number }
        Returns: undefined
      }
      guardar_prueba_servidor: {
        Args: { p_estado: Json; p_sesion: string; p_usuario: string; p_version?: number }
        Returns: undefined
      }
      hilo_docente: {
        Args: { p_sesion: string; p_seccion?: string }
        Returns: {
          creado: string
          rol: string
          texto: string
        }[]
      }
      leer_prueba: { Args: { p_sesion: string }; Returns: Json }
      metricas_docente: {
        Args: { semanas?: number; p_seccion?: string }
        Returns: {
          alumnos: number
          semana: string
          tema: string
          turnos: number
        }[]
      }
      practicas_docente: {
        Args: { p_dias?: number; p_seccion?: string }
        Returns: {
          accion: string
          alumno: string
          caso: number
          clasificador: string | null
          creado: string
          de_demo: boolean
          fase: string
          ms: number | null
          nivel: number
          practica_id: string
          rama: string | null
          resultado: string | null
          revelo: boolean
          tema: string
          terminado: boolean
          texto: string | null
        }[]
      }
      pruebas_docente: {
        Args: { p_dias?: number; p_seccion?: string }
        Returns: {
          actualizado: string
          alumno: string
          de_demo: boolean
          estado: Json
          sesion_id: string
        }[]
      }
      mis_errores: {
        Args: Record<PropertyKey, never>
        Returns: {
          creado: string
          detalle: string
          texto: string
          tipo_error: string
          turno_id: string
        }[]
      }
      mis_pruebas: {
        Args: Record<PropertyKey, never>
        Returns: {
          actualizado: string
          estado: Json
          sesion_id: string
        }[]
      }
      intentos_seguridad_docente: {
        Args: { p_dias?: number }
        Returns: { dia: string; tipo: string; total: number }[]
      }
      purgar_intentos_seguridad: { Args: Record<PropertyKey, never>; Returns: number }
      // Prueba de entrada (20261224100000): solo el servidor; sus tablas no están abiertas a nadie.
      prueba_entrar: { Args: { p_usuario: string; p_codigo: string }; Returns: Json }
      prueba_estado: { Args: { p_usuario: string; p_id?: string }; Returns: Json }
      prueba_guardar: {
        Args: {
          p_editor: string
          p_entregar?: boolean
          p_id: string
          p_parte: string
          p_paso: number
          p_posicion: number
          p_respuestas: Json
          p_usuario: string
          p_version: number
        }
        Returns: Json
      }
      reservar_uso: { Args: Record<PropertyKey, never>; Returns: boolean }
      reservar_uso_ruta: { Args: { p_ruta: string }; Returns: boolean }
      turnos_docente: {
        Args: { p_dias?: number; p_seccion?: string }
        Returns: {
          alumno: string
          creado: string
          de_demo: boolean
          detalle: string | null
          fuera_material: boolean | null
          paginas: Json
          politica: string | null
          resuelto: boolean | null
          rol: string
          sesion_id: string
          texto: string
          tipo_error: string | null
          turno_id: string
          validado: boolean | null
          valoracion: number | null
          vector: Json | null
        }[]
      }
      // Vista del desarrollador (20261224200000): cada función comprueba que quien llama es del equipo y entró con Google.
      es_equipo: { Args: Record<PropertyKey, never>; Returns: boolean }
      equipo_turnos: {
        Args: { p_desde?: number; p_ensayos?: boolean; p_sesion?: string }
        Returns: {
          alumno: number
          causa: string | null
          creado: string
          detalle: string | null
          ensayo: boolean
          nota: string | null
          paginas: Json
          politica: string | null
          resuelta: boolean | null
          rol: string
          sesion_id: string
          texto: string | null
          tipo_error: string | null
          turno_id: string
          validado: boolean | null
          valoracion: number | null
          version: string | null
        }[]
      }
      equipo_marcadas: {
        Args: { p_desde?: number; p_limite?: number }
        Returns: {
          alumno: number
          causa: string
          creado: string
          ensayo: boolean
          nota: string
          resuelta: boolean
          sesion_id: string
          texto: string | null
          turno_id: string
          version: string | null
        }[]
      }
      equipo_marcar: {
        Args: { p_causa: string | null; p_nota?: string; p_resuelta?: boolean; p_turno: string }
        Returns: undefined
      }
      equipo_encuesta: {
        Args: Record<PropertyKey, never>
        Returns: { ensayos: number; momento: string; preguntas: Json; respondieron: number; totales: Json | null }[]
      }
      equipo_entregas: { Args: { p_ensayos?: boolean }; Returns: { alumno: number; momento: string }[] }
      equipo_practica: {
        Args: { p_desde?: number; p_ensayos?: boolean; p_limite?: number }
        Returns: {
          ayudas: Json
          banco_id: string
          detenidos: Json
          ejercicio: number
          empezaron: number
          es_cierre: boolean
          para_repasar: number
          pregunta: string | null
          tema: string
          terminaron: number
          vieron_solucion: number
        }[]
      }
      equipo_quiz: {
        Args: { p_desde?: number; p_ensayos?: boolean; p_limite?: number }
        Returns: {
          enunciado: string | null
          formato: string
          id: string
          intentos: number
          maximo: number
          omitidos: number
          puntos: number
          tema: string
          texto: string | null
        }[]
      }
      centro_alumnos: {
        Args: Record<PropertyKey, never>
        Returns: {
          alumno: number | null
          codigo: string | null
          conversaciones: number
          correo: string | null
          ensayo: boolean
          errores: number
          escribio: string | null
          mensajes: number
          nombre: string | null
          practicas: number
          quizzes: number
          ultima: string | null
        }[]
      }
      centro_inicio: { Args: { p_ensayos?: boolean }; Returns: Json }
      centro_alumno: { Args: { p_alumno: number }; Returns: Json }
      centro_encuesta: {
        Args: { p_ensayos?: boolean }
        Returns: { momento: string; preguntas: Json; respondieron: number; respuestas: Json; totales: Json }[]
      }
      centro_marcadas: {
        Args: { p_desde?: number; p_ensayos?: boolean; p_limite?: number; p_resueltas?: boolean }
        Returns: Database["public"]["Functions"]["equipo_marcadas"]["Returns"]
      }
      centro_marcar: {
        Args: { p_antes: Json; p_causa: string | null; p_nota?: string; p_resuelta?: boolean; p_turno: string }
        Returns: Json
      }
      centro_turnos: {
        Args: Database["public"]["Functions"]["equipo_turnos"]["Args"]
        Returns: (Database["public"]["Functions"]["equipo_turnos"]["Returns"][number] & { sin_respaldo: boolean })[]
      }
      centro_pulso: { Args: Record<PropertyKey, never>; Returns: string }
      // Solo el servidor: lee, a nombre de la docente ya identificada, lo que hace falta para calcular su sala.
      sala_docente: {
        Args: { p_dias?: number; p_docente: string; p_que: string; p_seccion?: string }
        Returns: Json[]
      }
      validar_etiqueta: {
        Args: { p_ok: boolean | null; p_turno: string }
        Returns: undefined
      }
      usuarios_para_listas: {
        Args: { p_correos: string[] }
        Returns: { correo: string; user_id: string }[]
      }
      valorar_respuesta: {
        Args: { p_turno: string; p_valor: number | null }
        Returns: undefined
      }
      vaciar_datos_prueba: {
        Args: { p_docente: string }
        Returns: undefined
      }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends (DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never) = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends (PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never) = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  public: {
    Enums: {},
  },
} as const
