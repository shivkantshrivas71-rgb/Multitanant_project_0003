export default function Input({
  id,
  label,
  leftIcon,
  rightAction,
  className = "",
  ...props
}) {
  const controlClasses = [
    "input-control",
    leftIcon ? "" : "no-left-icon",
    rightAction ? "has-right-action" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className="input-field-wrap">
      {label && (
        <label className="input-label" htmlFor={id}>
          {label}
        </label>
      )}
      <div className="input-icon-box">
        {leftIcon && <span className="input-left-icon">{leftIcon}</span>}
        <input id={id} className={controlClasses} {...props} />
        {rightAction}
      </div>
    </div>
  );
}

