/** Server-resolved capability names used only to tailor workspace navigation.
 * Every backend operation remains responsible for its own authorization.
 */
export type Permission = string;

export function hasAnyPermission(
  capabilities: ReadonlySet<string>,
  required?: Permission | readonly Permission[],
): boolean {
  if (!required) return true;
  const options = Array.isArray(required) ? required : [required];
  return options.some((permission) => capabilities.has(permission));
}
