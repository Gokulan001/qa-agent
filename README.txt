The \? escapes the ? character because in regex, ? has a special meaning (means "zero or one of the preceding character"). Since "New here?" has a literal question mark, you need to escape it so regex treats it as plain text, not a special symbol.

^ = start of string, $ = end of string — together they ensure an exact match, not just "contains".