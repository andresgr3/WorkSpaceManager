namespace WorkSpaceManager.Shared.Common;

/// <summary>
/// Elimina saltos de linea de valores que vienen del usuario antes de escribirlos
/// en el log, para evitar la falsificacion de entradas de log (CWE-117, CodeQL cs/log-forging).
/// </summary>
public static class LogSanitizer
{
    public static string? Clean(string? value) => value?.Replace("\r", string.Empty).Replace("\n", string.Empty);
}
